import uuid
from datetime import UTC, datetime, time
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access, assert_restaurant_access
from app.models.billing import Invoice
from app.models.enums import OrderStatus, UserRole
from app.models.finance import ExpenseEntry
from app.models.inventory import Ingredient
from app.models.menu import CustomerOrder
from app.models.tenant import Branch
from app.modules.assistant.schemas import (
    AssistantMetric,
    AssistantPromptsResponse,
    AssistantQueryRequest,
    AssistantQueryResponse,
)

DEFAULT_OWNER_PROMPTS = [
    "What is today's revenue?",
    "Which dish sells the most?",
    "Which ingredients are running low?",
    "What are my highest expenses?",
    "Which branch performs best?",
    "What are my slowest business hours?",
    "What should I purchase tomorrow?",
]

DEFAULT_MANAGER_PROMPTS = [
    "Which dish sells the most?",
    "Which ingredients are running low?",
    "What are my slowest business hours?",
    "What should I purchase tomorrow?",
]

SENSITIVE_ACTION_KEYWORDS = (
    "execute payment",
    "issue refund",
    "refund now",
    "process refund",
    "delete ",
    "drop table",
    "transfer money",
    "pay supplier",
    "mark paid",
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _qty(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _ensure_assistant_access(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="The AI Business Assistant is restricted to Managers and Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _is_owner_or_admin(actor: AuthenticatedUser) -> bool:
    return actor.role in {UserRole.OWNER, UserRole.SUPER_ADMIN}


def _suggested_prompts_for(actor: AuthenticatedUser) -> list[str]:
    return DEFAULT_OWNER_PROMPTS if _is_owner_or_admin(actor) else DEFAULT_MANAGER_PROMPTS


def get_suggested_prompts(
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> AssistantPromptsResponse:
    _ensure_assistant_access(actor)
    assert_restaurant_access(actor, restaurant_id)
    return AssistantPromptsResponse(
        prompts=_suggested_prompts_for(actor),
        role=actor.role.value,
        read_only=True,
    )


def _classify_intent(question: str) -> str:
    q = question.lower().strip()
    if any(k in q for k in SENSITIVE_ACTION_KEYWORDS):
        return "sensitive_action_blocked"
    if any(k in q for k in ("purchase", "reorder", "buy", "tomorrow", "restock")):
        return "purchase_recommendations"
    if any(k in q for k in ("low stock", "low", "running low", "ingredient", "shortage", "stock")):
        return "low_stock"
    if any(k in q for k in ("expense", "spending", "highest cost", "spend", "rent", "overhead")):
        return "highest_expenses"
    if any(k in q for k in ("branch", "outlet", "location", "performs best")):
        return "best_branch"
    if any(k in q for k in ("slowest hour", "peak hour", "business hour", "hour", "quiet")):
        return "business_hours"
    if any(k in q for k in ("slow-moving", "slow moving", "least selling", "slowest dish")):
        return "slow_moving_dishes"
    if any(k in q for k in ("best", "top", "most", "popular", "selling")):
        return "best_selling_dish"
    if any(k in q for k in ("revenue", "sales", "earning", "income", "decrease", "drop", "today")):
        return "revenue_summary"
    return "business_overview"


def _require_owner_intent(actor: AuthenticatedUser, topic: str) -> None:
    if not _is_owner_or_admin(actor):
        raise AppError(
            message=(
                f"{topic} insights contain restricted financial data and are available "
                "only to Restaurant Owners."
            ),
            status_code=403,
            code="FORBIDDEN",
        )


def _load_branch_scope(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID | None,
    actor: AuthenticatedUser,
) -> list[uuid.UUID] | None:
    """Return allowed branch_ids or None for all branches of the restaurant."""
    if branch_id is not None:
        assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
        return [branch_id]
    if actor.role == UserRole.MANAGER:
        return list(actor.branch_ids)
    return None


def _handle_revenue_summary(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID] | None,
    question: str,
) -> tuple[str, list[AssistantMetric], list[str], str, str | None]:
    inv_q = select(Invoice).where(Invoice.restaurant_id == restaurant_id)
    ord_q = select(CustomerOrder).where(CustomerOrder.restaurant_id == restaurant_id)
    if branch_ids is not None:
        inv_q = inv_q.where(Invoice.branch_id.in_(branch_ids))
        ord_q = ord_q.where(CustomerOrder.branch_id.in_(branch_ids))

    invoices = list(db.scalars(inv_q).all())
    orders = list(db.scalars(ord_q).all())

    today_start = datetime.combine(datetime.now(UTC).date(), time.min, tzinfo=UTC)

    def _is_today(dt: datetime) -> bool:
        ts = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
        return ts >= today_start

    today_invoices = [i for i in invoices if _is_today(i.created_at)]
    today_gross = _money(sum((Decimal(i.subtotal_amount) for i in today_invoices), Decimal("0.00")))
    today_discounts = _money(
        sum((Decimal(i.discount_amount) for i in today_invoices), Decimal("0.00"))
    )
    today_refunds = _money(
        sum((Decimal(i.refunded_amount) for i in today_invoices), Decimal("0.00"))
    )
    today_net = _money(today_gross - today_discounts - today_refunds)

    total_gross = _money(sum((Decimal(i.subtotal_amount) for i in invoices), Decimal("0.00")))
    total_discounts = _money(sum((Decimal(i.discount_amount) for i in invoices), Decimal("0.00")))
    total_refunds = _money(sum((Decimal(i.refunded_amount) for i in invoices), Decimal("0.00")))
    total_net = _money(total_gross - total_discounts - total_refunds)

    active_orders = [o for o in orders if o.status != OrderStatus.CANCELLED]
    completed_orders = sum(1 for o in orders if o.status == OrderStatus.COMPLETED)
    cancelled_orders = sum(1 for o in orders if o.status == OrderStatus.CANCELLED)

    metrics = [
        AssistantMetric(
            label="Today's Net Revenue (UTC)",
            value=f"{today_net}",
            data_type="ACTUAL",
            detail=f"{len(today_invoices)} invoice(s) today",
        ),
        AssistantMetric(
            label="Total Net Revenue",
            value=f"{total_net}",
            data_type="ACTUAL",
            detail=f"Gross {total_gross} - Discounts {total_discounts} - Refunds {total_refunds}",
        ),
        AssistantMetric(
            label="Orders (Completed / Total Active)",
            value=f"{completed_orders} / {len(active_orders)}",
            data_type="ACTUAL",
            detail=f"{cancelled_orders} cancelled order(s)",
        ),
    ]

    if "decrease" in question.lower() or "drop" in question.lower():
        answer = (
            f"Recorded net revenue is {today_net} today ({total_net} total) across "
            f"{len(active_orders)} active order(s), with {cancelled_orders} cancelled "
            f"and {total_refunds} in refunds."
        )
        disclaimer = (
            "Causal diagnosis requires comparing multi-day historical periods. "
            "Check slow-moving dishes, cancellations, and peak-hour trends before acting."
        )
        return answer, metrics, ["invoices", "customer_orders"], "ACTUAL", disclaimer

    answer = (
        f"Today's net revenue is {today_net} from {len(today_invoices)} invoice(s). "
        f"Cumulative net revenue is {total_net} across {len(invoices)} invoice(s) "
        f"and {completed_orders} completed order(s)."
    )
    return answer, metrics, ["invoices", "customer_orders"], "ACTUAL", None


def _handle_dishes(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID] | None,
    slowest: bool,
) -> tuple[str, list[AssistantMetric], list[str], str, str | None]:
    ord_q = (
        select(CustomerOrder)
        .where(
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.status != OrderStatus.CANCELLED,
        )
        .options(selectinload(CustomerOrder.items))
    )
    if branch_ids is not None:
        ord_q = ord_q.where(CustomerOrder.branch_id.in_(branch_ids))

    orders = list(db.scalars(ord_q).all())
    qty_map: dict[str, int] = {}
    rev_map: dict[str, Decimal] = {}
    for order in orders:
        for line in order.items:
            name = line.item_name_snapshot
            qty_map[name] = qty_map.get(name, 0) + line.quantity
            rev_map[name] = _money(rev_map.get(name, Decimal("0.00")) + Decimal(line.line_total))

    if not qty_map:
        return (
            "No active order items have been recorded yet for the selected scope.",
            [],
            ["customer_orders", "customer_order_items"],
            "ACTUAL",
            None,
        )

    ordered = sorted(
        qty_map.items(),
        key=lambda kv: (kv[1], kv[0]) if slowest else (-kv[1], kv[0]),
    )[:5]
    metrics = [
        AssistantMetric(
            label=name,
            value=f"{qty} sold",
            data_type="ACTUAL",
            detail=f"Line total {rev_map[name]}",
        )
        for name, qty in ordered
    ]
    top_name, top_qty = ordered[0]
    if slowest:
        answer = (
            f"The slowest-moving ordered dish is {top_name} ({top_qty} unit(s) sold). "
            f"Showing the bottom {len(ordered)} item(s) by quantity."
        )
    else:
        answer = (
            f"The best-selling dish is {top_name} with {top_qty} unit(s) sold "
            f"(line total {rev_map[top_name]})."
        )
    return answer, metrics, ["customer_orders", "customer_order_items"], "ACTUAL", None


def _handle_low_stock(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID] | None,
) -> tuple[str, list[AssistantMetric], list[str], str, str | None]:
    q = select(Ingredient).where(
        Ingredient.restaurant_id == restaurant_id,
        Ingredient.is_active.is_(True),
    )
    if branch_ids is not None:
        q = q.where(Ingredient.branch_id.in_(branch_ids))

    ingredients = list(db.scalars(q).all())
    low = [i for i in ingredients if Decimal(i.current_stock) <= Decimal(i.min_stock_level)]
    low.sort(key=lambda i: (Decimal(i.current_stock) - Decimal(i.min_stock_level), i.name))

    if not low:
        return (
            f"All {len(ingredients)} active ingredient(s) are currently above minimum stock.",
            [
                AssistantMetric(
                    label="Low-Stock Ingredients",
                    value="0",
                    data_type="ACTUAL",
                    detail=f"Checked {len(ingredients)} active ingredient(s)",
                )
            ],
            ["ingredients"],
            "ACTUAL",
            None,
        )

    metrics = [
        AssistantMetric(
            label=ing.name,
            value=f"{_qty(Decimal(ing.current_stock))} {ing.unit}",
            data_type="ACTUAL",
            detail=f"Min level: {_qty(Decimal(ing.min_stock_level))} {ing.unit}",
        )
        for ing in low[:10]
    ]
    names = ", ".join(ing.name for ing in low[:5])
    answer = f"{len(low)} ingredient(s) are at or below minimum stock: {names}."
    return answer, metrics, ["ingredients"], "ACTUAL", None


def _handle_purchase_recommendations(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID] | None,
) -> tuple[str, list[AssistantMetric], list[str], str, str | None]:
    q = select(Ingredient).where(
        Ingredient.restaurant_id == restaurant_id,
        Ingredient.is_active.is_(True),
    )
    if branch_ids is not None:
        q = q.where(Ingredient.branch_id.in_(branch_ids))

    ingredients = list(db.scalars(q).all())
    suggestions: list[AssistantMetric] = []
    for ing in ingredients:
        cur = Decimal(ing.current_stock)
        min_lvl = Decimal(ing.min_stock_level)
        if cur <= min_lvl:
            target = max(min_lvl * Decimal("2.0"), Decimal("1.000"))
            qty = _qty(target - cur)
            est_cost = _money(qty * Decimal(ing.unit_cost))
            suggestions.append(
                AssistantMetric(
                    label=ing.name,
                    value=f"Order {qty} {ing.unit}",
                    data_type="RECOMMENDATION",
                    detail=f"Current {cur} {ing.unit}, min {min_lvl} {ing.unit}, est. {est_cost}",
                )
            )

    disclaimer = (
        "Suggested reorder quantities use a 2x minimum-stock replenishment rule "
        "(prediction/heuristic), not actual confirmed purchase orders. "
        "Review and approve any PO before ordering."
    )
    if not suggestions:
        return (
            "No urgent restock purchases are suggested right now; "
            "all ingredients are above minimum levels.",
            [],
            ["ingredients"],
            "RECOMMENDATION",
            disclaimer,
        )

    answer = (
        f"Recommended {len(suggestions)} ingredient(s) to purchase tomorrow based on "
        "current stock vs. minimum thresholds."
    )
    return answer, suggestions[:10], ["ingredients"], "RECOMMENDATION", disclaimer


def _handle_highest_expenses(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID] | None,
) -> tuple[str, list[AssistantMetric], list[str], str, str | None]:
    q = select(ExpenseEntry).where(ExpenseEntry.restaurant_id == restaurant_id)
    if branch_ids is not None:
        q = q.where(ExpenseEntry.branch_id.in_(branch_ids))

    entries = list(db.scalars(q).all())
    if not entries:
        return (
            "No operating expenses have been recorded yet for this scope.",
            [],
            ["expense_entries"],
            "ACTUAL",
            None,
        )

    by_cat: dict[str, Decimal] = {}
    for entry in entries:
        by_cat[entry.category] = _money(
            by_cat.get(entry.category, Decimal("0.00")) + Decimal(entry.amount)
        )

    ranked = sorted(by_cat.items(), key=lambda kv: (-kv[1], kv[0]))
    total = _money(sum(by_cat.values(), Decimal("0.00")))
    metrics = [
        AssistantMetric(
            label=cat,
            value=f"{amt}",
            data_type="ACTUAL",
            detail=f"{round(float(amt / total) * 100, 1)}% of recorded expenses"
            if total > 0
            else None,
        )
        for cat, amt in ranked[:5]
    ]
    top_cat, top_amt = ranked[0]
    answer = (
        f"Your highest expense category is {top_cat} at {top_amt} out of "
        f"{total} total recorded operating expenses."
    )
    return answer, metrics, ["expense_entries"], "ACTUAL", None


def _handle_best_branch(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
) -> tuple[str, list[AssistantMetric], list[str], str, str | None]:
    branches = list(db.scalars(select(Branch).where(Branch.restaurant_id == restaurant_id)).all())
    orders = list(
        db.scalars(
            select(CustomerOrder).where(
                CustomerOrder.restaurant_id == restaurant_id,
                CustomerOrder.status != OrderStatus.CANCELLED,
            )
        ).all()
    )

    rev_map: dict[uuid.UUID, Decimal] = {}
    cnt_map: dict[uuid.UUID, int] = {}
    for o in orders:
        rev_map[o.branch_id] = _money(
            rev_map.get(o.branch_id, Decimal("0.00")) + Decimal(o.total_amount)
        )
        cnt_map[o.branch_id] = cnt_map.get(o.branch_id, 0) + 1

    ranked = sorted(
        branches,
        key=lambda b: (-rev_map.get(b.id, Decimal("0.00")), -cnt_map.get(b.id, 0), b.name),
    )
    if not ranked:
        return "No branches found for this restaurant.", [], ["branches"], "ACTUAL", None

    metrics = [
        AssistantMetric(
            label=f"{b.name} ({b.code})",
            value=f"{rev_map.get(b.id, Decimal('0.00'))}",
            data_type="ACTUAL",
            detail=f"{cnt_map.get(b.id, 0)} active order(s)",
        )
        for b in ranked[:5]
    ]
    top = ranked[0]
    answer = (
        f"{top.name} ({top.code}) leads with {rev_map.get(top.id, Decimal('0.00'))} "
        f"across {cnt_map.get(top.id, 0)} active order(s)."
    )
    return answer, metrics, ["branches", "customer_orders"], "ACTUAL", None


def _handle_business_hours(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID] | None,
    question: str,
) -> tuple[str, list[AssistantMetric], list[str], str, str | None]:
    q = select(CustomerOrder).where(
        CustomerOrder.restaurant_id == restaurant_id,
        CustomerOrder.status != OrderStatus.CANCELLED,
    )
    if branch_ids is not None:
        q = q.where(CustomerOrder.branch_id.in_(branch_ids))

    orders = list(db.scalars(q).all())
    if not orders:
        return (
            "No order timestamps are recorded yet to identify peak or slowest hours.",
            [],
            ["customer_orders"],
            "ACTUAL",
            None,
        )

    hour_counts: dict[int, int] = {}
    for o in orders:
        ts = o.created_at.replace(tzinfo=UTC) if o.created_at.tzinfo is None else o.created_at
        hour_counts[ts.hour] = hour_counts.get(ts.hour, 0) + 1

    want_slowest = "slow" in question.lower() or "quiet" in question.lower()
    ranked = sorted(
        hour_counts.items(),
        key=lambda kv: (kv[1], kv[0]) if want_slowest else (-kv[1], kv[0]),
    )[:5]
    metrics = [
        AssistantMetric(
            label=f"{h:02d}:00–{h:02d}:59 UTC",
            value=f"{c} order(s)",
            data_type="ACTUAL",
        )
        for h, c in ranked
    ]
    top_h, top_c = ranked[0]
    label = "slowest" if want_slowest else "peak"
    answer = (
        f"Based on recorded orders, the {label} active hour is "
        f"{top_h:02d}:00 UTC ({top_c} order(s))."
    )
    return answer, metrics, ["customer_orders"], "ACTUAL", None


def ask_business_assistant(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: AssistantQueryRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> AssistantQueryResponse:
    """Answer business questions using strictly read-only authorized DB queries."""
    _ensure_assistant_access(actor)
    assert_restaurant_access(actor, restaurant_id)
    branch_ids = _load_branch_scope(
        db,
        restaurant_id=restaurant_id,
        branch_id=payload.branch_id,
        actor=actor,
    )

    intent = _classify_intent(payload.question)
    disclaimer: str | None = None

    if intent == "sensitive_action_blocked":
        answer = (
            "I am strictly read-only and cannot execute payments, refunds, transfers, or "
            "deletions. Please use the authorized POS/Billing or Finance workflows with "
            "proper approval."
        )
        metrics: list[AssistantMetric] = []
        sources: list[str] = []
        data_type = "RECOMMENDATION"
        disclaimer = "No data was modified and no financial action was executed."
    elif intent == "revenue_summary":
        _require_owner_intent(actor, "Revenue and financial")
        answer, metrics, sources, data_type, disclaimer = _handle_revenue_summary(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
            question=payload.question,
        )
    elif intent == "best_selling_dish":
        answer, metrics, sources, data_type, disclaimer = _handle_dishes(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
            slowest=False,
        )
    elif intent == "slow_moving_dishes":
        answer, metrics, sources, data_type, disclaimer = _handle_dishes(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
            slowest=True,
        )
    elif intent == "low_stock":
        answer, metrics, sources, data_type, disclaimer = _handle_low_stock(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
        )
    elif intent == "purchase_recommendations":
        answer, metrics, sources, data_type, disclaimer = _handle_purchase_recommendations(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
        )
    elif intent == "highest_expenses":
        _require_owner_intent(actor, "Expense")
        answer, metrics, sources, data_type, disclaimer = _handle_highest_expenses(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
        )
    elif intent == "best_branch":
        _require_owner_intent(actor, "Cross-branch revenue")
        answer, metrics, sources, data_type, disclaimer = _handle_best_branch(
            db,
            restaurant_id=restaurant_id,
        )
    elif intent == "business_hours":
        answer, metrics, sources, data_type, disclaimer = _handle_business_hours(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
            question=payload.question,
        )
    else:
        stock_answer, stock_metrics, stock_sources, _, _ = _handle_low_stock(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
        )
        dish_answer, dish_metrics, dish_sources, _, _ = _handle_dishes(
            db,
            restaurant_id=restaurant_id,
            branch_ids=branch_ids,
            slowest=False,
        )
        answer = f"{dish_answer} {stock_answer}"
        metrics = (dish_metrics[:2] + stock_metrics[:2])[:4]
        sources = sorted(set(stock_sources + dish_sources))
        data_type = "ACTUAL"
        disclaimer = (
            "Ask a specific question about revenue, best-selling dishes, low stock, "
            "expenses, branches, peak/slowest hours, or tomorrow's reorder suggestions."
        )

    record_audit_log(
        db,
        action="assistant.query",
        resource_type="assistant",
        resource_id=restaurant_id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"intent": intent, "data_type": data_type},
        ip_address=ip_address,
    )
    db.commit()

    return AssistantQueryResponse(
        question=payload.question,
        intent=intent,
        answer=answer,
        data_type=data_type,
        metrics=metrics,
        sources=sources,
        disclaimer=disclaimer,
        read_only=True,
        suggested_questions=_suggested_prompts_for(actor),
        generated_at=datetime.now(UTC),
    )

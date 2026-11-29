from decimal import Decimal
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base
from app.models import (
    Branch,
    CartItem,
    CartItemEvent,
    DiningTable,
    MenuCategory,
    MenuItem,
    Order,
    OrderRound,
    Restaurant,
    SharedCart,
    TableSession,
    TableSessionGuest,
)


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_collaborative_cart_and_order_round_schema(db_session: AsyncSession):
    rest = Restaurant(name="Cafe Aroma", slug="cafe-aroma", email="owner@cafearoma.in")
    db_session.add(rest)
    await db_session.flush()

    branch = Branch(restaurant_id=rest.id, name="Main", code="MAIN")
    db_session.add(branch)
    await db_session.flush()

    table = DiningTable(restaurant_id=rest.id, branch_id=branch.id, table_number="03")
    db_session.add(table)
    await db_session.flush()

    sess = TableSession(restaurant_id=rest.id, branch_id=branch.id, table_id=table.id, status="ACTIVE")
    db_session.add(sess)
    await db_session.flush()

    guest = TableSessionGuest(
        restaurant_id=rest.id,
        table_session_id=sess.id,
        guest_name="Rahul",
        guest_token="gst_rahul_123",
        is_host=True,
    )
    db_session.add(guest)
    await db_session.flush()

    cat = MenuCategory(restaurant_id=rest.id, name="Biryani")
    db_session.add(cat)
    await db_session.flush()

    item = MenuItem(restaurant_id=rest.id, category_id=cat.id, name="Chicken Biryani", base_price=Decimal("280.00"))
    db_session.add(item)
    await db_session.flush()

    cart = SharedCart(restaurant_id=rest.id, branch_id=branch.id, table_session_id=sess.id, round_number=1)
    db_session.add(cart)
    await db_session.flush()

    ci = CartItem(
        restaurant_id=rest.id,
        shared_cart_id=cart.id,
        menu_item_id=item.id,
        item_name=item.name,
        unit_price=Decimal("280.00"),
        quantity=1,
        added_by_guest_id=guest.id,
        added_by_name="Rahul",
    )
    db_session.add(ci)
    db_session.add(
        CartItemEvent(
            restaurant_id=rest.id,
            shared_cart_id=cart.id,
            actor_type="GUEST",
            actor_name="Rahul",
            action="ADDED",
            payload_json={"item": "Chicken Biryani", "qty": 1},
        )
    )
    order = Order(
        restaurant_id=rest.id,
        branch_id=branch.id,
        table_id=table.id,
        table_session_id=sess.id,
        order_number="ORD-R01",
        round_number=1,
        customer_summary="Rahul",
        idempotency_key="round-1-test",
        subtotal_amount=Decimal("280.00"),
        tax_amount=Decimal("14.00"),
        total_amount=Decimal("294.00"),
    )
    db_session.add(order)
    await db_session.flush()

    rnd = OrderRound(
        restaurant_id=rest.id,
        table_session_id=sess.id,
        round_number=1,
        order_id=order.id,
    )
    db_session.add(rnd)
    await db_session.commit()

    saved = (await db_session.execute(select(OrderRound).where(OrderRound.table_session_id == sess.id))).scalar_one()
    assert saved.round_number == 1

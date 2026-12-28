import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, assert_branch_access, get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.core.ws_manager import ws_manager
from app.models.auth import User
from app.models.enums import TableStatus, UserRole
from app.models.notifications import NotificationRecord
from app.models.tables import DiningTable
from app.models.tenant import Branch, Restaurant
from app.modules.tables.pdf_qr import generate_bulk_tables_qr_pdf, generate_table_qr_pdf
from app.modules.tables.schemas import (
    PublicQrGuestInfoRequest,
    PublicQrSessionResponse,
    PublicQrTableResponse,
    ReservationCreateRequest,
    ReservationResponse,
    TableAssignWaiterRequest,
    TableCreateRequest,
    TableMergeRequest,
    TableResponse,
    TableSessionOpenRequest,
    TableSessionResponse,
    TableStatusUpdateRequest,
    TableTransferRequest,
    TableUpdateRequest,
)
from app.modules.tables.service import (
    _get_table_verified,
    assign_waiter,
    change_table_status,
    close_table_session,
    create_reservation,
    create_table,
    get_public_qr_context,
    list_reservations,
    list_tables,
    merge_tables,
    open_table_session,
    rotate_qr_token,
    save_public_qr_guest_info,
    split_merged_tables,
    start_public_qr_session,
    transfer_table,
    update_table,
)

tables_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/tables",
    tags=["Tables & QR"],
)
public_qr_router = APIRouter(prefix="/qr", tags=["Public QR Ordering"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@tables_router.post("", response_model=TableResponse, status_code=201, summary="Create table")
def create_table_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: TableCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        create_table(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.get(
    "/qr-sheet.pdf",
    summary="Download a single printable A4 PDF sheet containing all branch table QR codes",
)
def download_bulk_qr_sheet_pdf_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    assert_branch_access(current, restaurant_id=restaurant_id, branch_id=branch_id)
    restaurant = db.get(Restaurant, restaurant_id)
    branch = db.get(Branch, branch_id)
    if restaurant is None or branch is None:
        return Response(status_code=404)

    rows = list_tables(db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current)
    origin = request.headers.get("Origin") or settings.cors_origins_list[0]
    table_dicts = [
        {
            "table_number": t.table_number,
            "label": t.label,
            "capacity": t.capacity,
            "scan_url": f"{origin.rstrip('/')}/qr/{t.qr_token}",
        }
        for t in rows
    ]
    pdf_bytes = generate_bulk_tables_qr_pdf(
        restaurant_name=restaurant.name,
        branch_name=branch.name,
        tables=table_dicts,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="dineos-{branch.code.lower()}-all-tables-qr.pdf"'
            )
        },
    )


@tables_router.get("", response_model=list[TableResponse], summary="List branch tables")
def list_tables_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    floor_id: uuid.UUID | None = None,
    status: TableStatus | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TableResponse]:
    return [
        TableResponse.model_validate(t)
        for t in list_tables(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
            floor_id=floor_id,
            status=status,
        )
    ]


@tables_router.patch("/{table_id}", response_model=TableResponse, summary="Update table")
def update_table_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        update_table(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            table_id=table_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.post(
    "/{table_id}/status",
    response_model=TableResponse,
    summary="Update table status",
)
def update_status_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableStatusUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        change_table_status(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            table_id=table_id,
            new_status=payload.status,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.post(
    "/{table_id}/assign-waiter",
    response_model=TableResponse,
    summary="Assign or unassign waiter",
)
def assign_waiter_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableAssignWaiterRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        assign_waiter(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            table_id=table_id,
            waiter_id=payload.waiter_id,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.post(
    "/{table_id}/rotate-qr",
    response_model=TableResponse,
    summary="Rotate table QR token",
)
def rotate_qr_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        rotate_qr_token(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            table_id=table_id,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.get("/{table_id}/qr-pdf", summary="Download printable QR card as PDF")
def download_qr_pdf_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    assert_branch_access(current, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
    )
    restaurant = db.get(Restaurant, restaurant_id)
    branch = db.get(Branch, branch_id)
    base_url = (
        settings.cors_origins_list[0] if settings.cors_origins_list else "http://localhost:3000"
    )
    scan_url = f"{base_url.rstrip('/')}/qr/{table.qr_token}"

    pdf_bytes = generate_table_qr_pdf(
        restaurant_name=restaurant.name if restaurant else "DineOS Restaurant",
        branch_name=branch.name if branch else "Main Branch",
        table_number=table.table_number,
        table_label=table.label,
        capacity=table.capacity,
        scan_url=scan_url,
    )
    filename = f"dineos-table-{table.table_number.lower()}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@tables_router.post(
    "/{table_id}/session",
    response_model=TableSessionResponse,
    status_code=201,
    summary="Open table session",
)
def open_session_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableSessionOpenRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableSessionResponse:
    return TableSessionResponse.model_validate(
        open_table_session(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            table_id=table_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.post(
    "/{table_id}/close-session",
    response_model=TableResponse,
    summary="Close table session and move to CLEANING",
)
def close_session_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        close_table_session(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            table_id=table_id,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.post("/{table_id}/merge", response_model=TableResponse, summary="Merge tables")
def merge_tables_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableMergeRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        merge_tables(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            primary_table_id=table_id,
            source_table_ids=payload.source_table_ids,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.post(
    "/{table_id}/split",
    response_model=list[TableResponse],
    summary="Split merged tables",
)
def split_tables_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TableResponse]:
    return [
        TableResponse.model_validate(t)
        for t in split_merged_tables(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            primary_table_id=table_id,
            actor=current,
            ip_address=_client_ip(request),
        )
    ]


@tables_router.post(
    "/{table_id}/transfer",
    response_model=TableResponse,
    summary="Transfer active table session to another available table",
)
def transfer_table_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableTransferRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    return TableResponse.model_validate(
        transfer_table(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            source_table_id=table_id,
            target_table_id=payload.target_table_id,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@tables_router.get(
    "/reservations",
    response_model=list[ReservationResponse],
    summary="List branch table reservations",
)
def list_reservations_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReservationResponse]:
    return [
        ReservationResponse.model_validate(r)
        for r in list_reservations(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
        )
    ]


@tables_router.post(
    "/reservations",
    response_model=ReservationResponse,
    status_code=201,
    summary="Create table reservation",
)
def create_reservation_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: ReservationCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReservationResponse:
    return ReservationResponse.model_validate(
        create_reservation(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


# --- Public QR endpoints (no authentication required, zero internal IDs exposed) ---


@public_qr_router.get(
    "/{qr_token}",
    response_model=PublicQrTableResponse,
    summary="Resolve public table QR token",
)
def resolve_public_qr_endpoint(
    qr_token: str,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicQrTableResponse:
    enforce_rate_limit(request, scope="public_qr_lookup", limit=60)
    return get_public_qr_context(db, qr_token=qr_token)


@public_qr_router.post(
    "/{qr_token}/session",
    response_model=PublicQrSessionResponse,
    summary="Start or resume a customer QR table session",
)
def start_public_qr_session_endpoint(
    qr_token: str,
    request: Request,
    guest_count: int = 1,
    db: Session = Depends(get_db),
) -> PublicQrSessionResponse:
    enforce_rate_limit(request, scope="public_qr_session", limit=30)
    return start_public_qr_session(db, qr_token=qr_token, guest_count=guest_count)


@public_qr_router.post(
    "/{qr_token}/guest-info",
    response_model=PublicQrSessionResponse,
    summary="Save customer name and WhatsApp number for receipt delivery",
)
async def save_public_qr_guest_info_endpoint(
    qr_token: str,
    payload: PublicQrGuestInfoRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicQrSessionResponse:
    enforce_rate_limit(request, scope="public_qr_guest_info", limit=30)
    result = save_public_qr_guest_info(
        db,
        qr_token=qr_token,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
    )
    table = db.scalar(select(DiningTable).where(DiningTable.qr_token == qr_token))
    if table is not None:
        await ws_manager.broadcast_event(
            restaurant_id=table.restaurant_id,
            branch_id=table.branch_id,
            event="table.updated",
            payload={"table_id": str(table.id), "status": table.status.value},
        )
        if table.assigned_waiter_id is None:
            waiters = list(
                db.scalars(
                    select(User).where(
                        User.restaurant_id == table.restaurant_id,
                        User.role == UserRole.WAITER,
                        User.is_active.is_(True),
                    )
                ).all()
            )
            for waiter in waiters:
                db.add(
                    NotificationRecord(
                        restaurant_id=table.restaurant_id,
                        recipient_user_id=waiter.id,
                        channel="IN_APP",
                        priority="HIGH",
                        title=f"New Guest at Table {table.table_number}",
                        body=(
                            f"{result.customer_name or 'Guest'} is seated at "
                            f"Table {table.table_number}. Tap Accept Table to serve."
                        ),
                        delivery_status="DELIVERED",
                    )
                )
            if waiters:
                db.commit()
            await ws_manager.broadcast_event(
                restaurant_id=table.restaurant_id,
                branch_id=table.branch_id,
                event="table.guest_waiting",
                payload={
                    "table_id": str(table.id),
                    "table_number": table.table_number,
                    "customer_name": result.customer_name or "Guest",
                },
            )
    return result

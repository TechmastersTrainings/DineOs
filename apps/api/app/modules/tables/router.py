from datetime import UTC, datetime
import io
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
import qrcode
import qrcode.image.svg
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.foundation import Branch
from app.models.ordering import DiningTable, TableQRToken, TableSession
from app.modules.audit.service import record_audit_log

router = APIRouter(prefix="/tables", tags=["Tables & QR Management"])


class TableCreate(BaseModel):
    branch_id: uuid.UUID
    table_number: str = Field(min_length=1, max_length=32)
    zone: str | None = Field(default=None, max_length=64)
    capacity: int = Field(default=4, ge=1, le=30)


class TableUpdate(BaseModel):
    table_number: str | None = Field(default=None, min_length=1, max_length=32)
    zone: str | None = Field(default=None, max_length=64)
    capacity: int | None = Field(default=None, ge=1, le=30)
    is_active: bool | None = None
    status: str | None = Field(default=None, pattern="^(AVAILABLE|OCCUPIED|BILL_REQUESTED|CLEANING)$")


def _new_qr_token() -> str:
    return f"qr_{secrets.token_urlsafe(24)}"


@router.get("")
async def list_tables(
    branch_id: uuid.UUID | None = None,
    ctx: TenantContext = Depends(require_permissions("tables:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(DiningTable).where(
        DiningTable.restaurant_id == ctx.restaurant_id,
        DiningTable.deleted_at.is_(None),
    )
    if branch_id:
        stmt = stmt.where(DiningTable.branch_id == branch_id)
    tables = (await db.execute(stmt.order_by(DiningTable.table_number.asc()))).scalars().all()

    table_ids = [t.id for t in tables]
    qr_by_table: dict[uuid.UUID, str] = {}
    session_by_table: dict[uuid.UUID, uuid.UUID] = {}

    if table_ids:
        qr_rows = (
            await db.execute(
                select(TableQRToken.table_id, TableQRToken.token).where(
                    TableQRToken.table_id.in_(table_ids),
                    TableQRToken.is_active.is_(True),
                )
            )
        ).all()
        for tid, tok in qr_rows:
            qr_by_table.setdefault(tid, tok)

        sess_rows = (
            await db.execute(
                select(TableSession.table_id, TableSession.id)
                .where(
                    TableSession.table_id.in_(table_ids),
                    TableSession.status != "CLOSED",
                )
                .order_by(TableSession.opened_at.desc())
            )
        ).all()
        for tid, sid in sess_rows:
            session_by_table.setdefault(tid, sid)

    return [
        {
            "id": t.id,
            "branch_id": t.branch_id,
            "table_number": t.table_number,
            "zone": t.zone,
            "capacity": t.capacity,
            "status": t.status,
            "is_active": t.is_active,
            "qr_token": qr_by_table.get(t.id),
            "active_session_id": session_by_table.get(t.id),
        }
        for t in tables
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_table(
    payload: TableCreate,
    ctx: TenantContext = Depends(require_permissions("tables:write")),
    db: AsyncSession = Depends(get_db),
):
    branch = (
        await db.execute(
            select(Branch).where(
                Branch.id == payload.branch_id,
                Branch.restaurant_id == ctx.restaurant_id,
                Branch.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not branch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")

    existing = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.branch_id == branch.id,
                DiningTable.table_number == payload.table_number.strip(),
                DiningTable.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Table number already exists in branch")

    table = DiningTable(
        restaurant_id=ctx.restaurant_id,
        branch_id=branch.id,
        table_number=payload.table_number.strip(),
        zone=payload.zone,
        capacity=payload.capacity,
    )
    db.add(table)
    await db.flush()

    qr = TableQRToken(
        restaurant_id=ctx.restaurant_id,
        table_id=table.id,
        token=_new_qr_token(),
        is_active=True,
    )
    db.add(qr)
    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="TABLE_CREATED",
        resource_type="dining_table",
        resource_id=str(table.id),
    )
    await db.commit()
    return {
        "id": table.id,
        "branch_id": table.branch_id,
        "table_number": table.table_number,
        "zone": table.zone,
        "capacity": table.capacity,
        "status": table.status,
        "is_active": table.is_active,
        "qr_token": qr.token,
    }


@router.patch("/{table_id}")
async def update_table(
    table_id: uuid.UUID,
    payload: TableUpdate,
    ctx: TenantContext = Depends(require_permissions("tables:write")),
    db: AsyncSession = Depends(get_db),
):
    table = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.id == table_id,
                DiningTable.restaurant_id == ctx.restaurant_id,
                DiningTable.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(table, field, val)
    await db.commit()
    return {"id": table.id, "status": table.status, "is_active": table.is_active}


@router.post("/{table_id}/regenerate-qr")
async def regenerate_qr(
    table_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("tables:write")),
    db: AsyncSession = Depends(get_db),
):
    table = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.id == table_id,
                DiningTable.restaurant_id == ctx.restaurant_id,
                DiningTable.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    now = datetime.now(UTC)
    old_tokens = (
        await db.execute(
            select(TableQRToken).where(
                TableQRToken.table_id == table.id,
                TableQRToken.is_active.is_(True),
            )
        )
    ).scalars().all()
    for t in old_tokens:
        t.is_active = False
        t.revoked_at = now

    new_qr = TableQRToken(
        restaurant_id=ctx.restaurant_id,
        table_id=table.id,
        token=_new_qr_token(),
        is_active=True,
    )
    db.add(new_qr)
    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="QR_REGENERATED",
        resource_type="dining_table",
        resource_id=str(table.id),
    )
    await db.commit()
    return {"table_id": table.id, "qr_token": new_qr.token}


@router.get("/{table_id}/qr-svg")
async def get_table_qr_svg(
    table_id: uuid.UUID,
    origin: str = Query(default="http://localhost:3000"),
    download: bool = Query(default=False),
    ctx: TenantContext = Depends(require_permissions("tables:read")),
    db: AsyncSession = Depends(get_db),
):
    table = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.id == table_id,
                DiningTable.restaurant_id == ctx.restaurant_id,
                DiningTable.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    qr_row = (
        await db.execute(
            select(TableQRToken).where(
                TableQRToken.table_id == table.id,
                TableQRToken.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if not qr_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active QR token for table")

    target_url = f"{origin.rstrip('/')}/t/{qr_row.token}"
    img = qrcode.make(target_url, image_factory=qrcode.image.svg.SvgPathImage, box_size=12, border=2)
    buf = io.BytesIO()
    img.save(buf)
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="DineOS-Table-{table.table_number}-QR.svg"'
    return Response(content=buf.getvalue(), media_type="image/svg+xml", headers=headers)

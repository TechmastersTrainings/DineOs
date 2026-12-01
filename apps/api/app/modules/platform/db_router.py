import csv
import io
import json
import re
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base, engine, get_db
from app.core.dependencies import TenantContext
from app.models.foundation import Restaurant
from app.modules.audit.service import record_audit_log
from app.modules.platform.router import require_super_admin

router = APIRouter(prefix="/admin/database", tags=["Platform Database Portal"])

SENSITIVE_COLUMNS = {"password_hash", "token_hash", "guest_token", "secret_key", "api_key"}
FORBIDDEN_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|GRANT|REVOKE|ATTACH|DETACH|PRAGMA|VACUUM)\b",
    re.IGNORECASE,
)


def _serialize_cell(col_name: str, val: Any) -> Any:
    if col_name.lower() in SENSITIVE_COLUMNS:
        return "••••••••" if val is not None else None
    if val is None or isinstance(val, (str, int, float, bool)):
        return val
    if isinstance(val, (dict, list)):
        return val
    return str(val)


class ReadOnlyQueryRequest(BaseModel):
    sql: str = Field(min_length=6, max_length=4000)


@router.get("/tables")
async def list_database_tables(
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    tables_out = []
    for name in sorted(Base.metadata.tables.keys()):
        table = Base.metadata.tables[name]
        count = int((await db.execute(select(func.count()).select_from(table))).scalar_one())
        tables_out.append(
            {
                "name": name,
                "row_count": count,
                "columns": [
                    {
                        "name": col.name,
                        "type": str(col.type),
                        "nullable": bool(col.nullable),
                        "primary_key": bool(col.primary_key),
                        "masked": col.name.lower() in SENSITIVE_COLUMNS,
                    }
                    for col in table.columns
                ],
            }
        )

    alembic_version = None
    try:
        res = (await db.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))).first()
        if res:
            alembic_version = res[0]
    except Exception:
        alembic_version = None

    return {
        "dialect": engine.dialect.name,
        "alembic_version": alembic_version,
        "total_tables": len(tables_out),
        "tables": tables_out,
    }


@router.get("/tables/{table_name}/rows")
async def browse_table_rows(
    table_name: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    restaurant_code: str | None = Query(default=None),
    q: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    table = Base.metadata.tables.get(table_name)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    stmt = select(table)
    count_stmt = select(func.count()).select_from(table)

    if restaurant_code and "restaurant_id" in table.c:
        rest = (
            await db.execute(select(Restaurant).where(Restaurant.restaurant_code == restaurant_code.strip()))
        ).scalar_one_or_none()
        if not rest:
            return {"table": table_name, "total": 0, "columns": [c.name for c in table.columns], "rows": []}
        stmt = stmt.where(table.c.restaurant_id == rest.id)
        count_stmt = count_stmt.where(table.c.restaurant_id == rest.id)

    if q and q.strip():
        term = f"%{q.strip()}%"
        text_cols = [c for c in table.columns if "CHAR" in str(c.type).upper() or "TEXT" in str(c.type).upper()]
        if text_cols:
            cond = or_(*(c.ilike(term) for c in text_cols[:6]))
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

    if "created_at" in table.c:
        stmt = stmt.order_by(table.c.created_at.desc())

    total = int((await db.execute(count_stmt)).scalar_one())
    rows_raw = (await db.execute(stmt.limit(limit).offset(offset))).mappings().all()

    col_names = [c.name for c in table.columns]
    rows = [{k: _serialize_cell(k, row[k]) for k in col_names} for row in rows_raw]

    await record_audit_log(
        db,
        restaurant_id=None,
        actor_user_id=ctx.user_id,
        action="SUPER_ADMIN_DB_BROWSE",
        resource_type="database_table",
        resource_id=table_name,
        metadata={"limit": limit, "offset": offset, "restaurant_code": restaurant_code},
    )
    await db.commit()

    return {"table": table_name, "total": total, "columns": col_names, "rows": rows}


@router.get("/tables/{table_name}/export.csv")
async def export_table_csv(
    table_name: str,
    restaurant_code: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    table = Base.metadata.tables.get(table_name)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    stmt = select(table)
    if restaurant_code and "restaurant_id" in table.c:
        rest = (
            await db.execute(select(Restaurant).where(Restaurant.restaurant_code == restaurant_code.strip()))
        ).scalar_one_or_none()
        if rest:
            stmt = stmt.where(table.c.restaurant_id == rest.id)

    rows_raw = (await db.execute(stmt.limit(1000))).mappings().all()
    col_names = [c.name for c in table.columns]

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(col_names)
    for row in rows_raw:
        writer.writerow([_serialize_cell(k, row[k]) for k in col_names])
    buf.seek(0)

    await record_audit_log(
        db,
        restaurant_id=None,
        actor_user_id=ctx.user_id,
        action="SUPER_ADMIN_DB_EXPORT",
        resource_type="database_table",
        resource_id=table_name,
    )
    await db.commit()

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={table_name}.csv"},
    )


@router.post("/query")
async def execute_readonly_sql(
    payload: ReadOnlyQueryRequest,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    raw_sql = payload.sql.strip().rstrip(";")
    upper = raw_sql.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only read-only SELECT queries are allowed")
    if ";" in raw_sql or FORBIDDEN_SQL_RE.search(raw_sql):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query contains forbidden keywords or multiple statements",
        )

    bounded_sql = f"SELECT * FROM ({raw_sql}) AS _dineos_q LIMIT 100"
    start = time.perf_counter()
    try:
        result = await db.execute(text(bounded_sql))
        col_names = list(result.keys())
        rows_raw = result.fetchall()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Query error: {exc}") from exc
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    rows = [{col: _serialize_cell(col, row[idx]) for idx, col in enumerate(col_names)} for row in rows_raw]

    await record_audit_log(
        db,
        restaurant_id=None,
        actor_user_id=ctx.user_id,
        action="SUPER_ADMIN_DB_QUERY",
        resource_type="database",
        metadata={"row_count": len(rows), "execution_ms": elapsed_ms},
    )
    await db.commit()

    return {"columns": col_names, "rows": rows, "row_count": len(rows), "execution_ms": elapsed_ms}


@router.get("/restaurants/{restaurant_code}/backup.json")
async def export_restaurant_backup_json(
    restaurant_code: str,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    rest = (
        await db.execute(select(Restaurant).where(Restaurant.restaurant_code == restaurant_code.strip()))
    ).scalar_one_or_none()
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant ID not found")

    bundle: dict[str, Any] = {
        "restaurant_code": rest.restaurant_code,
        "restaurant_id": str(rest.id),
        "tables": {},
    }
    for name in sorted(Base.metadata.tables.keys()):
        table = Base.metadata.tables[name]
        if "restaurant_id" in table.c:
            rows_raw = (
                await db.execute(select(table).where(table.c.restaurant_id == rest.id).limit(2000))
            ).mappings().all()
            col_names = [c.name for c in table.columns]
            bundle["tables"][name] = [{k: _serialize_cell(k, r[k]) for k in col_names} for r in rows_raw]

    await record_audit_log(
        db,
        restaurant_id=rest.id,
        actor_user_id=ctx.user_id,
        action="SUPER_ADMIN_DB_BACKUP",
        resource_type="restaurant",
        resource_id=str(rest.id),
    )
    await db.commit()

    return JSONResponse(
        content=json.loads(json.dumps(bundle, default=str)),
        headers={"Content-Disposition": f"attachment; filename={rest.restaurant_code}-backup.json"},
    )

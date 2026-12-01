import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import create_app
from app.models.foundation import User


@pytest.mark.asyncio
async def test_restaurant_ids_staff_codes_incidents_and_super_admin_profile(tmp_path):
    db_file = tmp_path / "gov.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", future=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as seed_db:
        seed_db.add(
            User(
                email="platform@dineos.in",
                full_name="Platform Super Admin",
                password_hash=hash_password("SuperSecret123!"),
                is_super_admin=True,
                is_active=True,
            )
        )
        await seed_db.commit()

    app = create_app()

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Onboard two restaurants -> DINE-REST-000001 and DINE-REST-000002
        r1 = await client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Cafe Aroma",
                "branch_name": "Indiranagar",
                "owner_name": "Aarav",
                "owner_email": "aarav@aroma.in",
                "password": "Password123!",
            },
        )
        assert r1.status_code == 201
        h1 = {"Authorization": f"Bearer {r1.json()['access_token']}"}
        rest1_id = r1.json()["restaurant_id"]

        r2 = await client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Spice Villa",
                "branch_name": "Main",
                "owner_name": "Meera",
                "owner_email": "meera@spice.in",
                "password": "Password123!",
            },
        )
        assert r2.status_code == 201

        cur1 = await client.get("/api/v1/restaurants/current", headers=h1)
        assert cur1.status_code == 200
        assert cur1.json()["restaurant_code"] == "DINE-REST-000001"

        # 2. Create Waiter & Kitchen staff -> WAIT-0001, KIT-0001
        w = await client.post(
            "/api/v1/staff",
            headers=h1,
            json={
                "full_name": "Ravi Waiter",
                "email": "ravi@aroma.in",
                "password": "Password123!",
                "role_name": "WAITER",
                "branch_ids": r1.json()["branch_ids"],
            },
        )
        assert w.status_code == 201
        assert w.json()["staff_code"] == "WAIT-0001"

        k = await client.post(
            "/api/v1/staff",
            headers=h1,
            json={
                "full_name": "Chef Vikram",
                "email": "vikram@aroma.in",
                "password": "Password123!",
                "role_name": "KITCHEN",
                "branch_ids": r1.json()["branch_ids"],
            },
        )
        assert k.status_code == 201
        assert k.json()["staff_code"] == "KIT-0001"

        # 3. Owner opens support ticket -> TKT-000001
        tkt = await client.post(
            "/api/v1/restaurants/support-tickets",
            headers=h1,
            json={"subject": "KDS sync slow", "priority": "HIGH", "message": "Kitchen tickets delayed"},
        )
        assert tkt.status_code == 201
        assert tkt.json()["ticket_code"] == "TKT-000001"

        # 4. Super Admin login & search by DINE-REST-000001
        sa_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "platform@dineos.in", "password": "SuperSecret123!"},
        )
        assert sa_login.status_code == 200
        sa_h = {"Authorization": f"Bearer {sa_login.json()['access_token']}"}

        ov = await client.get("/api/v1/admin/overview?q=DINE-REST-000001", headers=sa_h)
        assert ov.status_code == 200
        assert len(ov.json()["restaurants"]) == 1
        assert ov.json()["restaurants"][0]["restaurant_code"] == "DINE-REST-000001"

        # 5. Report duplicate incident twice -> grouped into 1 incident with frequency=2
        inc1 = await client.post(
            "/api/v1/admin/incidents",
            headers=sa_h,
            json={
                "restaurant_id": rest1_id,
                "affected_module": "Waiter Portal",
                "error_category": "KITCHEN_SUBMIT_FAILED",
                "description": "Waiter unable to send order to kitchen",
                "severity": "CRITICAL",
            },
        )
        assert inc1.status_code == 201
        inc2 = await client.post(
            "/api/v1/admin/incidents",
            headers=sa_h,
            json={
                "restaurant_id": rest1_id,
                "affected_module": "Waiter Portal",
                "error_category": "KITCHEN_SUBMIT_FAILED",
                "description": "Waiter unable to send order to kitchen",
                "severity": "CRITICAL",
            },
        )
        assert inc2.status_code == 201
        assert inc2.json()["incident_code"] == inc1.json()["incident_code"]
        assert inc2.json()["frequency"] == 2

        res_inc = await client.patch(
            f"/api/v1/admin/incidents/{inc1.json()['id']}",
            headers=sa_h,
            json={"status": "RESOLVED", "resolution_notes": "Fixed kitchen queue dispatch"},
        )
        assert res_inc.status_code == 200

        # 6. 360° Restaurant Profile + Timeline + CSV Export + No Password Exposure
        prof = await client.get(f"/api/v1/admin/restaurants/{rest1_id}/profile", headers=sa_h)
        assert prof.status_code == 200
        pdata = prof.json()
        assert pdata["restaurant"]["restaurant_code"] == "DINE-REST-000001"
        assert len(pdata["accounts"]) == 3
        for acc in pdata["accounts"]:
            assert "password_hash" not in acc
            assert "password" not in acc
        categories = {e["category"] for e in pdata["activity_timeline"]}
        assert {"REGISTRATION", "STAFF", "SUPPORT", "TECHNICAL", "RESOLUTION"}.issubset(categories)

        csv_resp = await client.get(f"/api/v1/admin/restaurants/{rest1_id}/activity/export.csv", headers=sa_h)
        assert csv_resp.status_code == 200
        assert "Event Code,Category" in csv_resp.text

        # 7. Database Portal: Schema, Masked Rows, Read-Only SQL, Forbidden Mutating SQL, RBAC
        db_tables = await client.get("/api/v1/admin/database/tables", headers=sa_h)
        assert db_tables.status_code == 200
        assert db_tables.json()["total_tables"] >= 10

        user_rows = await client.get("/api/v1/admin/database/tables/users/rows", headers=sa_h)
        assert user_rows.status_code == 200
        assert all(r["password_hash"] == "••••••••" for r in user_rows.json()["rows"])

        good_sql = await client.post(
            "/api/v1/admin/database/query",
            headers=sa_h,
            json={"sql": "SELECT restaurant_code, name FROM restaurants"},
        )
        assert good_sql.status_code == 200
        assert good_sql.json()["row_count"] == 2

        bad_sql = await client.post(
            "/api/v1/admin/database/query",
            headers=sa_h,
            json={"sql": "DROP TABLE restaurants"},
        )
        assert bad_sql.status_code == 400

        non_admin_db = await client.get("/api/v1/admin/database/tables", headers=h1)
        assert non_admin_db.status_code == 403

        # 8. Super Admin Delete Restaurant (r2) & Verify Audit + Removal
        rest2_id = r2.json()["restaurant_id"]
        del_r2 = await client.delete(f"/api/v1/admin/restaurants/{rest2_id}", headers=sa_h)
        assert del_r2.status_code == 200
        assert del_r2.json()["deleted"] is True
        ov_after = await client.get("/api/v1/admin/overview", headers=sa_h)
        assert ov_after.json()["total_restaurants"] == 1

    await engine.dispose()

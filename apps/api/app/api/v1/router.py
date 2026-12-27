from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.assistant.router import assistant_router
from app.modules.auth.router import router as auth_router
from app.modules.automation.router import automation_router
from app.modules.billing.router import billing_router
from app.modules.crm.router import crm_router
from app.modules.employees.router import employees_router
from app.modules.finance.router import finance_router
from app.modules.inventory.router import inventory_router
from app.modules.kds.router import kds_router
from app.modules.menu.router import menu_router, public_menu_router
from app.modules.notifications.router import notifications_router
from app.modules.orders.router import orders_router, ws_router
from app.modules.purchases.router import purchases_router, suppliers_router
from app.modules.reports.router import reports_router
from app.modules.reservations.router import public_reservations_router, reservations_router
from app.modules.restaurants.router import router as restaurants_router
from app.modules.saas.router import saas_admin_router, support_router
from app.modules.tables.router import public_qr_router, tables_router
from app.modules.users.router import router as users_router
from app.modules.waiter.router import waiter_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(restaurants_router)
api_v1_router.include_router(tables_router)
api_v1_router.include_router(public_qr_router)
api_v1_router.include_router(menu_router)
api_v1_router.include_router(public_menu_router)
api_v1_router.include_router(orders_router)
api_v1_router.include_router(kds_router)
api_v1_router.include_router(waiter_router)
api_v1_router.include_router(billing_router)
api_v1_router.include_router(inventory_router)
api_v1_router.include_router(suppliers_router)
api_v1_router.include_router(purchases_router)
api_v1_router.include_router(employees_router)
api_v1_router.include_router(finance_router)
api_v1_router.include_router(crm_router)
api_v1_router.include_router(reservations_router)
api_v1_router.include_router(public_reservations_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(automation_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(assistant_router)
api_v1_router.include_router(saas_admin_router)
api_v1_router.include_router(support_router)
api_v1_router.include_router(ws_router)

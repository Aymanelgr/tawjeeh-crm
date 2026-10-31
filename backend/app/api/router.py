from fastapi import APIRouter

from app.api.routers import (
    agents,
    chat,
    dashboard,
    health,
    landing_pages,
    leads,
    password_reset_requests,
    products,
    public,
    purchases,
    settings,
    system,
    users,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(public.router)
api_router.include_router(password_reset_requests.router)
api_router.include_router(products.router)
api_router.include_router(landing_pages.router)
api_router.include_router(leads.router)
api_router.include_router(purchases.router)
api_router.include_router(agents.router)
api_router.include_router(dashboard.router)
api_router.include_router(chat.router)
api_router.include_router(system.router)
api_router.include_router(settings.router)
api_router.include_router(users.router)

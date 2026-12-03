from fastapi import APIRouter, Depends

from app.api.dependencies import guard_every_request
from app.api.v1.routes import (
    access_links,
    ai,
    askme,
    askme_with_ai,
    auth,
    charts,
    command_center,
    dashboards,
    documents,
    health,
    insight_library,
    shared_pages,
    sql_workspace,
    uploads,
)

# Open to anyone, signed in or not: whether the API is up, signing in and out, an invite or reset
# link, and a share link. Every other endpoint needs a working session, and many a permission too
# (require() on their routers; tests/test_permissions.py checks each).
PUBLIC_ENDPOINTS = frozenset(
    {
        health.health,
        auth.sign_in,
        auth.sign_out,
        access_links.preview_link,
        access_links.set_password,
        shared_pages.read_shared_page,
    }
)

api_router = APIRouter(dependencies=[Depends(guard_every_request(PUBLIC_ENDPOINTS))])
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(dashboards.router)
api_router.include_router(sql_workspace.router)
api_router.include_router(uploads.router)
api_router.include_router(shared_pages.router)
api_router.include_router(insight_library.router)
api_router.include_router(askme.router)
api_router.include_router(askme_with_ai.router)
api_router.include_router(charts.router)
api_router.include_router(command_center.router)
api_router.include_router(access_links.router)
api_router.include_router(ai.router)

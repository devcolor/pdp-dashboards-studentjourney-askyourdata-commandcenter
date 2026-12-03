from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import SessionDep, require
from app.schemas.dashboard import (
    DASHBOARD_PAGE_PERMISSIONS,
    DASHBOARD_PAGES,
    Dashboard,
    DashboardFilters,
    DashboardName,
    FilterOptions,
)
from app.services import dashboards as service
from app.services.cohort_frames import load_filter_options

router = APIRouter(prefix="/dashboards")


@router.get("/filter-options", tags=["Shared"])
async def get_filter_options(organization: str, session: SessionDep) -> FilterOptions:
    """What each filter can be set to for one college, leaving out values it has no records for."""
    return await load_filter_options(session, organization)


def _dashboard_endpoint(name: DashboardName) -> Callable[..., Awaitable[Dashboard]]:
    async def get_dashboard(
        filters: Annotated[DashboardFilters, Query()], session: SessionDep
    ) -> Dashboard:
        return await service.build_dashboard(session, name, filters)

    return get_dashboard


# One route per dashboard, under its page, so the API docs list each one as the app shows it. Each
# needs its page's permission: 401 signed out, 403 for a role without it, checked before any query,
# so a forbidden dashboard never gets as far as "records not built".
for page, tabs in DASHBOARD_PAGES.items():
    for tab, name in tabs:
        router.add_api_route(
            f"/{name}",
            _dashboard_endpoint(name),
            methods=["GET"],
            dependencies=[Depends(require(DASHBOARD_PAGE_PERMISSIONS[page]))],
            tags=[page],
            summary=f"{tab} tab",
            description="The tab's stat tiles and panels, counting only the students that match "
            "the filters.",
            operation_id=f"get_dashboard_{name.replace('-', '_')}",
        )

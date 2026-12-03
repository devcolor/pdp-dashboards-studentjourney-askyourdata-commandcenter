"""Sharing a dashboard page by link: what to share, and the frozen snapshot a link opens."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.dashboard import Dashboard, DashboardFilters, DashboardName


class SharedPageCreate(BaseModel):
    page: str = Field(description='The page as the app names it, e.g. "Leadership".')
    dashboards: list[DashboardName] = Field(
        min_length=1, description="The page's tabs to include, by dashboard name, in tab order."
    )
    filters: DashboardFilters = Field(description="The filters the page is showing.")


class SharedPageCreated(BaseModel):
    token: str = Field(description="What the link carries: /share/<token>.")
    expires_at: datetime


class SharedTab(BaseModel):
    label: str
    dashboard: Dashboard


class SharedPageRead(BaseModel):
    page: str
    college: str | None = Field(description="The college the numbers are for; empty for all.")
    filters: DashboardFilters
    as_of: datetime = Field(description="When it was shared: the date the figures tie out to.")
    data_updated_at: datetime | None = Field(description="When the data was last loaded.")
    expires_at: datetime
    hidden_group_size: int = Field(
        description="Groups of this many students or fewer are left out: no value, no count."
    )
    privacy_rule: str = Field(description="The rule, as the page states it.")
    tabs: list[SharedTab]

"""Charts built from the catalog: what to draw (a spec), and the chart that comes back."""

from typing import Literal

from pydantic import BaseModel, Field

from app.services.chart_catalog import ChartKind, Intent, MeasureKind

CollegeCode = Literal["EXAMPLE_B", "EXAMPLE_A", "MOCK"]


class ChartSpec(BaseModel):
    """What to draw, by catalog ids: never SQL. An insight stores this as its strategy."""

    intent: Intent | None = Field(default=None, description="What it should show; picks the chart.")
    measures: list[str] = Field(min_length=1, max_length=3, description="Measure ids, in order.")
    across: str = Field(description="The grouping id across the chart.")
    split_by: str | None = Field(default=None, description="A grouping id to split one measure by.")
    kind: ChartKind | None = Field(default=None, description="Empty: the recommended chart.")


class ChartQuery(BaseModel):
    spec: ChartSpec
    college: CollegeCode


class ChartPoint(BaseModel):
    x: str
    series: str
    value: float | None = Field(
        description="Empty when fewer than the minimum students are behind it."
    )


class ChartResult(BaseModel):
    """A chart run on the latest data: its rows in x / series / value, and how to draw them."""

    title: str
    kind: ChartKind
    available_kinds: list[ChartKind] = Field(description="The kinds that fit, best first.")
    unit: Literal["%", "students"]
    x_label: str
    series: list[str] = Field(description="The lines or bars shown, in order.")
    rows: list[ChartPoint]
    left_out_groups: list[str] = Field(description="Split groups beyond the largest shown.")
    hidden_count: int = Field(description="Values left out: too few students behind them.")
    sql: str = Field(description="The read-only query the server ran.")
    notes: list[str] = Field(
        default_factory=list,
        description="What to know reading it: definitions, where data is from.",
    )
    fields: list[str] = Field(
        default_factory=list, description="The data it reads, in plain words."
    )


class MeasureOption(BaseModel):
    id: str
    label: str
    definition: str
    kind: MeasureKind


class GroupingOption(BaseModel):
    id: str
    label: str
    is_time: bool
    note: str | None


class ChartKindOption(BaseModel):
    id: ChartKind
    label: str
    good_for: str


class IntentOption(BaseModel):
    id: Intent
    label: str
    example: str
    kinds: list[ChartKind]


class CollegeOption(BaseModel):
    id: CollegeCode
    label: str


class ChartOptions(BaseModel):
    """Chart Studio's menus: what can be charted now. Retired measures and groupings aren't here."""

    measures: list[MeasureOption]
    groupings: list[GroupingOption]
    colleges: list[CollegeOption]
    chart_kinds: list[ChartKindOption]
    intents: list[IntentOption]
    min_group_size: int
    max_series: int
    max_pie_slices: int

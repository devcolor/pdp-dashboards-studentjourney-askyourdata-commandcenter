"""The activities view's settings, from config/student_journey/example_b_event_attendance.yaml.

Someone changes the activity-count bands or the activity type labels by editing that file,
with no code change. The API reads it once when it starts and won't start if it's wrong.
"""

from functools import cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError, model_validator

from app.core.config import SERVER_ROOT

SETTINGS_FILE = SERVER_ROOT / "config" / "student_journey" / "example_b_event_attendance.yaml"
LOWEST_COUNT = 0
# The types an ACTIVITY row may have (normalized-data-model/sources/example_b_event_attendance/
# source.yaml). The file's other event types belong to career prep.
ACTIVITY_TYPES = frozenset({"ATHLETIC", "CAREER", "CLUB", "OTHER", "SOCIAL"})


def _counts(lowest: int, highest: int) -> str:
    return str(lowest) if lowest == highest else f"{lowest} to {highest}"


class CountBand(BaseModel):
    """A group of activity counts. `highest` left out holds every count from `lowest` up."""

    label: str
    lowest: int
    highest: int | None = None

    def holds(self, count: int) -> bool:
        return self.lowest <= count and (self.highest is None or count <= self.highest)


class ActivitySettings(BaseModel):
    bands: list[CountBand]
    type_labels: dict[str, str]

    @model_validator(mode="after")
    def _bands_cover_every_count_once(self) -> ActivitySettings:
        """Fewest first, each starting where the last ended, from 0 up; only the last open-ended."""
        if not self.bands:
            raise ValueError("there are no bands")
        expected = LOWEST_COUNT
        for position, band in enumerate(self.bands):
            if band.highest is not None and band.lowest > band.highest:
                raise ValueError(f'band "{band.label}" starts above where it ends')
            if band.lowest > expected:
                raise ValueError(f"no band holds {_counts(expected, band.lowest - 1)}")
            if band.lowest < expected:
                first = expected == LOWEST_COUNT
                where = "starts below 0" if first else "overlaps the band before it"
                raise ValueError(f'band "{band.label}" {where}')
            if band.highest is None:
                if position != len(self.bands) - 1:
                    raise ValueError(
                        f'band "{band.label}" has no highest count, but only the last band may '
                        "leave it out"
                    )
                return self
            expected = band.highest + 1
        raise ValueError(
            f"no band holds {expected} or more: leave out the last band's highest count"
        )

    @model_validator(mode="after")
    def _every_activity_type_has_a_label(self) -> ActivitySettings:
        if unknown := sorted(set(self.type_labels) - ACTIVITY_TYPES):
            allowed = ", ".join(sorted(ACTIVITY_TYPES))
            raise ValueError(
                f"type_labels names {', '.join(unknown)}, not an activity type ({allowed})"
            )
        if missing := sorted(ACTIVITY_TYPES - set(self.type_labels)):
            raise ValueError(f"type_labels has no label for {', '.join(missing)}")
        return self

    @property
    def band_labels(self) -> list[str]:
        """The bands' labels, fewest first."""
        return [band.label for band in self.bands]

    def band_of(self, count: int) -> str:
        """The label of the band holding a student's activity count."""
        if count < LOWEST_COUNT:
            raise ValueError(f"an activity count can't be below 0, not {count}")
        return next(band.label for band in self.bands if band.holds(count))


def read_activity_settings(path: Path) -> ActivitySettings:
    """The settings in `path`, or an error that names the file and says what's wrong."""
    try:
        return ActivitySettings.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except ValidationError as error:
        problems = "; ".join(issue["msg"].removeprefix("Value error, ") for issue in error.errors())
        raise ValueError(f"{path.name} isn't valid: {problems}") from None


@cache
def activity_settings() -> ActivitySettings:
    return read_activity_settings(SETTINGS_FILE)

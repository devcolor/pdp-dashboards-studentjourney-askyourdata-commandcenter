"""The class attendance view's settings, from
config/student_journey/example_a_class_attendance.yaml.

Someone changes the attendance bands, the two stretches of the term, what counts as good
attendance or the pass mark by editing that file, with no code change. The API reads it once
when it starts and won't start if it's wrong.
"""

import math
from functools import cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError, model_validator

from app.core.config import SERVER_ROOT

SETTINGS_FILE = SERVER_ROOT / "config" / "student_journey" / "example_a_class_attendance.yaml"
LOWEST_PERCENT, HIGHEST_PERCENT = 0, 100
LOWEST_GRADE, HIGHEST_GRADE = 0.0, 4.0


def _percents(lowest: int, highest: int) -> str:
    return f"{lowest}%" if lowest == highest else f"{lowest} to {highest}%"


def whole_percent(rate: float) -> int:
    """An attendance rate (0 to 1) as a whole percent, rounded down: 0.899 is 89, 1.0 is 100.

    The rate is first rounded to nine decimal places, so arithmetic noise such as
    0.29 * 100 = 28.999999999999996 still counts as 29.
    """
    if not 0 <= rate <= 1:
        raise ValueError(f"an attendance rate must be between 0 and 1, not {rate}")
    return math.floor(round(rate * 100, 9))


class AttendanceBand(BaseModel):
    label: str
    lowest: int
    highest: int


class TermWindow(BaseModel):
    """A stretch of a class's term, in percent of the term from its first day to its last."""

    start: float
    end: float


class AttendanceSettings(BaseModel):
    bands: list[AttendanceBand]
    first_window: TermWindow
    middle_window: TermWindow
    good_attendance: float
    pass_mark: float

    @model_validator(mode="after")
    def _bands_cover_every_percent_once(self) -> AttendanceSettings:
        """Lowest first, each starting where the last ended, from 0 to 100."""
        expected = LOWEST_PERCENT
        for band in self.bands:
            if band.lowest > band.highest:
                raise ValueError(f'band "{band.label}" starts above where it ends')
            if band.lowest > expected:
                raise ValueError(f"no band holds {_percents(expected, band.lowest - 1)}")
            if band.lowest < expected:
                first = expected == LOWEST_PERCENT
                where = "starts below 0%" if first else "overlaps the band before it"
                raise ValueError(f'band "{band.label}" {where}')
            expected = band.highest + 1
        if expected <= HIGHEST_PERCENT:
            raise ValueError(f"no band holds {_percents(expected, HIGHEST_PERCENT)}")
        if expected > HIGHEST_PERCENT + 1:
            raise ValueError(f"the last band goes past {HIGHEST_PERCENT}%")
        return self

    @model_validator(mode="after")
    def _windows_sit_in_the_term_apart(self) -> AttendanceSettings:
        """Each within 0 to 100, starting before it ends; one may end where the other starts."""
        windows = {"first_window": self.first_window, "middle_window": self.middle_window}
        for name, window in windows.items():
            if not LOWEST_PERCENT <= window.start <= HIGHEST_PERCENT:
                raise ValueError(f"{name} starts outside 0 to 100%")
            if not LOWEST_PERCENT <= window.end <= HIGHEST_PERCENT:
                raise ValueError(f"{name} ends outside 0 to 100%")
            if window.start >= window.end:
                raise ValueError(f"{name} doesn't start before it ends")
        first, middle = self.first_window, self.middle_window
        if first.start < middle.end and middle.start < first.end:
            raise ValueError("first_window and middle_window overlap")
        return self

    @model_validator(mode="after")
    def _thresholds_are_in_range(self) -> AttendanceSettings:
        if not LOWEST_PERCENT <= self.good_attendance <= HIGHEST_PERCENT:
            raise ValueError("good_attendance must be within 0 to 100%")
        if not LOWEST_GRADE <= self.pass_mark <= HIGHEST_GRADE:
            raise ValueError("pass_mark must be within 0 to 4, PDP's grade scale")
        return self

    @property
    def band_labels(self) -> list[str]:
        """The bands' labels, lowest first."""
        return [band.label for band in self.bands]

    def band_of(self, rate: float) -> str:
        """The label of the band holding `rate` (0 to 1), as a whole percent rounded down."""
        percent = whole_percent(rate)
        return next(band.label for band in self.bands if band.lowest <= percent <= band.highest)


def read_attendance_settings(path: Path) -> AttendanceSettings:
    """The settings in `path`, or an error that names the file and says what's wrong."""
    try:
        return AttendanceSettings.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except ValidationError as error:
        problems = "; ".join(issue["msg"].removeprefix("Value error, ") for issue in error.errors())
        raise ValueError(f"{path.name} isn't valid: {problems}") from None


@cache
def attendance_settings() -> AttendanceSettings:
    return read_attendance_settings(SETTINGS_FILE)

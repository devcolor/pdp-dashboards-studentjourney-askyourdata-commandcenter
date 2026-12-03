"""The orientation view's settings, from config/student_journey/example_a_orientation_survey.yaml.

Someone changes the rating bands or the resource labels by editing that file,
with no code change. The API reads it once when it starts and won't start if it's wrong.
"""

from functools import cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError, model_validator

from app.core.config import SERVER_ROOT

SETTINGS_FILE = SERVER_ROOT / "config" / "student_journey" / "example_a_orientation_survey.yaml"
LOWEST_RATING, HIGHEST_RATING = 1, 10


def _ratings(lowest: int, highest: int) -> str:
    return str(lowest) if lowest == highest else f"{lowest} to {highest}"


class RatingBand(BaseModel):
    label: str
    lowest: int
    highest: int


class OrientationSettings(BaseModel):
    bands: list[RatingBand]
    resource_labels: dict[str, str] = {}

    @model_validator(mode="after")
    def _bands_cover_every_rating_once(self) -> OrientationSettings:
        """Lowest first, each starting where the last ended, from 1 to 10."""
        expected = LOWEST_RATING
        for band in self.bands:
            if band.lowest > band.highest:
                raise ValueError(f'band "{band.label}" starts above where it ends')
            if band.lowest > expected:
                raise ValueError(f"no band holds {_ratings(expected, band.lowest - 1)}")
            if band.lowest < expected:
                first = expected == LOWEST_RATING
                where = "starts below 1" if first else "overlaps the band before it"
                raise ValueError(f'band "{band.label}" {where}')
            expected = band.highest + 1
        if expected <= HIGHEST_RATING:
            raise ValueError(f"no band holds {_ratings(expected, HIGHEST_RATING)}")
        if expected > HIGHEST_RATING + 1:
            raise ValueError(f"the last band goes past {HIGHEST_RATING}")
        return self

    def band_of(self, rating: int) -> str:
        return next(band.label for band in self.bands if band.lowest <= rating <= band.highest)

    def resource_label(self, value: str) -> str:
        return self.resource_labels.get(value, value)


def read_orientation_settings(path: Path) -> OrientationSettings:
    """The settings in `path`, or an error that names the file and says what's wrong."""
    try:
        return OrientationSettings.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except ValidationError as error:
        problems = "; ".join(issue["msg"].removeprefix("Value error, ") for issue in error.errors())
        raise ValueError(f"{path.name} isn't valid: {problems}") from None


@cache
def orientation_settings() -> OrientationSettings:
    return read_orientation_settings(SETTINGS_FILE)

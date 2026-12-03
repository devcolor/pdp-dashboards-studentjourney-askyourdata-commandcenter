"""The activities view's settings file: activity-count bands and type labels, edited not coded."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.services.activity_settings import (
    ACTIVITY_TYPES,
    SETTINGS_FILE,
    activity_settings,
    read_activity_settings,
)
from app.services.uploads.datasets import find_dataset

DEFAULT_BANDS: list[tuple[str, int, int | None]] = [
    ("None", 0, 0),
    ("1–2", 1, 2),
    ("3–5", 3, 5),
    ("6+", 6, None),
]
DEFAULT_TYPE_LABELS = {
    "CLUB": "Clubs",
    "ATHLETIC": "Athletics",
    "SOCIAL": "Social",
    "CAREER": "Career",
    "OTHER": "Other",
}


def _band(label: str, lowest: int, highest: int | None) -> dict[str, Any]:
    band: dict[str, Any] = {"label": label, "lowest": lowest}
    if highest is not None:
        band["highest"] = highest
    return band


def _settings_file(tmp_path: Path, **changes: Any) -> Path:
    """A settings file with the shipped defaults, except for `changes`."""
    content: dict[str, Any] = {"bands": DEFAULT_BANDS, "type_labels": DEFAULT_TYPE_LABELS} | changes
    content["bands"] = [_band(*band) for band in content["bands"]]
    path = tmp_path / "example_b_event_attendance.yaml"
    path.write_text(yaml.safe_dump(content, allow_unicode=True))
    return path


def test_the_shipped_file_has_the_default_settings() -> None:
    settings = activity_settings()

    assert [(b.label, b.lowest, b.highest) for b in settings.bands] == DEFAULT_BANDS
    assert settings.band_labels == ["None", "1–2", "3–5", "6+"]
    assert settings.type_labels == DEFAULT_TYPE_LABELS


@pytest.mark.parametrize(
    ("count", "band"),
    [(0, "None"), (1, "1–2"), (2, "1–2"), (3, "3–5"), (5, "3–5"), (6, "6+"), (40, "6+")],
)
def test_a_count_falls_in_the_band_holding_it(count: int, band: str) -> None:
    assert activity_settings().band_of(count) == band


def test_a_count_below_0_is_refused() -> None:
    with pytest.raises(ValueError, match="can't be below 0"):
        activity_settings().band_of(-1)


def test_every_activity_type_is_one_the_source_rule_allows() -> None:
    event_type = next(
        column
        for column in find_dataset("example_b_event_attendance").columns
        if column.name == "event_type"
    )

    assert set(event_type.allowed_values) >= ACTIVITY_TYPES
    assert activity_settings().type_labels["ATHLETIC"] == "Athletics"


def test_changing_the_file_changes_the_bands(tmp_path: Path) -> None:
    path = _settings_file(tmp_path, bands=[("Few", 0, 3), ("Many", 4, None)])

    settings = read_activity_settings(path)

    assert settings.band_of(3) == "Few" and settings.band_of(4) == "Many"
    assert activity_settings().band_of(4) == "3–5"
    assert settings.band_labels == ["Few", "Many"]


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"bands": [("a", 1, 2), ("b", 3, None)]}, "no band holds 0"),
        ({"bands": [("a", -1, 2), ("b", 3, None)]}, 'band "a" starts below 0'),
        ({"bands": [("a", 0, 2), ("b", 5, None)]}, "no band holds 3 to 4"),
        ({"bands": [("a", 0, 2), ("b", 4, None)]}, "no band holds 3"),
        ({"bands": [("a", 0, 2), ("b", 2, None)]}, 'band "b" overlaps the band before it'),
        ({"bands": [("a", 0, 2), ("b", 5, 3)]}, 'band "b" starts above where it ends'),
        (
            {"bands": [("a", 0, 2), ("b", 3, None), ("c", 6, None)]},
            'band "b" has no highest count, but only the last band may leave it out',
        ),
        ({"bands": [("a", 0, 2), ("b", 3, 5)]}, "no band holds 6 or more"),
        ({"bands": []}, "there are no bands"),
        (
            {"type_labels": DEFAULT_TYPE_LABELS | {"RESUME": "Résumés"}},
            "type_labels names RESUME, not an activity type",
        ),
        (
            {"type_labels": {k: v for k, v in DEFAULT_TYPE_LABELS.items() if k != "OTHER"}},
            "type_labels has no label for OTHER",
        ),
    ],
)
def test_wrong_settings_are_refused_in_plain_words(
    tmp_path: Path, changes: dict, problem: str
) -> None:
    path = _settings_file(tmp_path, **changes)

    with pytest.raises(ValueError, match="example_b_event_attendance.yaml isn't valid") as raised:
        read_activity_settings(path)
    assert problem in str(raised.value)


def test_the_settings_file_is_in_the_server_folder() -> None:
    assert SETTINGS_FILE.is_file()

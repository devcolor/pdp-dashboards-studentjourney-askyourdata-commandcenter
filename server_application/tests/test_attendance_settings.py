"""The class attendance view's settings file: bands, term windows, thresholds, edited not coded."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.services.attendance_settings import (
    SETTINGS_FILE,
    attendance_settings,
    read_attendance_settings,
    whole_percent,
)

DEFAULT_BANDS = [
    ("0–49%", 0, 49),
    ("50–69%", 50, 69),
    ("70–79%", 70, 79),
    ("80–89%", 80, 89),
    ("90–100%", 90, 100),
]


def _settings_file(tmp_path: Path, **changes: Any) -> Path:
    """A settings file with the shipped defaults, except for `changes`."""
    content: dict[str, Any] = {
        "bands": DEFAULT_BANDS,
        "first_window": {"start": 0, "end": 33},
        "middle_window": {"start": 33, "end": 67},
        "good_attendance": 80,
        "pass_mark": 1.7,
    } | changes
    content["bands"] = [
        {"label": name, "lowest": lo, "highest": hi} for name, lo, hi in content["bands"]
    ]
    path = tmp_path / "example_a_class_attendance.yaml"
    path.write_text(yaml.safe_dump(content))
    return path


def test_the_shipped_file_has_the_default_settings() -> None:
    settings = attendance_settings()

    assert [(b.label, b.lowest, b.highest) for b in settings.bands] == DEFAULT_BANDS
    assert settings.band_labels == [name for name, _, _ in DEFAULT_BANDS]
    assert (settings.first_window.start, settings.first_window.end) == (0, 33)
    assert (settings.middle_window.start, settings.middle_window.end) == (33, 67)
    assert settings.good_attendance == 80
    assert settings.pass_mark == 1.7


@pytest.mark.parametrize(
    ("rate", "band"),
    [
        (0.0, "0–49%"),
        (0.49, "0–49%"),
        (0.5, "50–69%"),
        (0.29 + 0.4, "50–69%"),
        (0.7, "70–79%"),
        (0.899, "80–89%"),
        (0.9, "90–100%"),
        (1.0, "90–100%"),
    ],
)
def test_a_rate_falls_in_the_band_holding_its_whole_percent_rounded_down(
    rate: float, band: str
) -> None:
    assert attendance_settings().band_of(rate) == band


def test_rounding_down_ignores_arithmetic_noise() -> None:
    assert 0.29 * 100 < 29
    assert whole_percent(0.29) == 29
    assert whole_percent(0.899) == 89
    assert whole_percent(1.0) == 100


@pytest.mark.parametrize("rate", [-0.01, 1.01])
def test_a_rate_outside_0_to_1_is_refused(rate: float) -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        attendance_settings().band_of(rate)


def test_changing_the_file_changes_the_bands(tmp_path: Path) -> None:
    path = _settings_file(tmp_path, bands=[("Low", 0, 74), ("High", 75, 100)])

    settings = read_attendance_settings(path)

    assert settings.band_of(0.749) == "Low" and settings.band_of(0.75) == "High"
    assert settings.band_labels == ["Low", "High"]


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"bands": [("a", 0, 49), ("b", 51, 100)]}, "no band holds 50%"),
        ({"bands": [("a", 0, 49), ("b", 60, 100)]}, "no band holds 50 to 59%"),
        ({"bands": [("a", 0, 50), ("b", 50, 100)]}, 'band "b" overlaps the band before it'),
        ({"bands": [("a", 0, 49), ("b", 50, 89)]}, "no band holds 90 to 100%"),
        ({"bands": [("a", 0, 49), ("b", 50, 110)]}, "the last band goes past 100%"),
        ({"bands": [("a", -5, 49), ("b", 50, 100)]}, 'band "a" starts below 0%'),
        ({"bands": [("a", 0, 49), ("b", 90, 50)]}, 'band "b" starts above where it ends'),
        (
            {"middle_window": {"start": 30, "end": 67}},
            "first_window and middle_window overlap",
        ),
        ({"middle_window": {"start": 33, "end": 120}}, "middle_window ends outside 0 to 100%"),
        ({"first_window": {"start": -10, "end": 33}}, "first_window starts outside 0 to 100%"),
        ({"first_window": {"start": 33, "end": 33}}, "first_window doesn't start before it ends"),
        ({"good_attendance": 101}, "good_attendance must be within 0 to 100%"),
        ({"pass_mark": 4.3}, "pass_mark must be within 0 to 4"),
        ({"pass_mark": -1}, "pass_mark must be within 0 to 4"),
    ],
)
def test_wrong_settings_are_refused_in_plain_words(
    tmp_path: Path, changes: dict, problem: str
) -> None:
    path = _settings_file(tmp_path, **changes)

    with pytest.raises(ValueError, match="example_a_class_attendance.yaml isn't valid") as raised:
        read_attendance_settings(path)
    assert problem in str(raised.value)


def test_one_window_may_end_where_the_next_starts(tmp_path: Path) -> None:
    path = _settings_file(
        tmp_path,
        first_window={"start": 0, "end": 50},
        middle_window={"start": 50, "end": 100},
    )

    assert read_attendance_settings(path).middle_window.start == 50


def test_the_settings_file_is_in_the_server_folder() -> None:
    assert SETTINGS_FILE.is_file()

"""The orientation view's settings file: rating bands and resource labels, edited not coded."""

from pathlib import Path

import pytest
import yaml

from app.services.orientation_settings import (
    SETTINGS_FILE,
    orientation_settings,
    read_orientation_settings,
)
from app.services.uploads.datasets import find_dataset


def _settings_file(tmp_path: Path, bands: list[tuple[str, int, int]]) -> Path:
    path = tmp_path / "example_a_orientation_survey.yaml"
    content = {"bands": [{"label": name, "lowest": lo, "highest": hi} for name, lo, hi in bands]}
    path.write_text(yaml.safe_dump(content))
    return path


def test_the_shipped_file_has_three_bands_and_a_label_for_every_resource() -> None:
    settings = orientation_settings()
    resources = next(
        column
        for column in find_dataset("example_a_orientation_survey").columns
        if column.name == "resources_used"
    )

    assert [settings.band_of(rating) for rating in (1, 4, 5, 7, 8, 10)] == [
        "1 to 4",
        "1 to 4",
        "5 to 7",
        "5 to 7",
        "8 to 10",
        "8 to 10",
    ]
    assert set(settings.resource_labels) == set(resources.allowed_values)
    assert len(settings.resource_labels) == 11
    assert "Barriers" not in settings.resource_labels


def test_changing_the_file_changes_the_bands(tmp_path: Path) -> None:
    path = _settings_file(tmp_path, [("Low", 1, 6), ("High", 7, 10)])

    settings = read_orientation_settings(path)

    assert settings.band_of(6) == "Low" and settings.band_of(7) == "High"


@pytest.mark.parametrize(
    ("bands", "problem"),
    [
        ([("a", 1, 4), ("b", 6, 10)], "no band holds 5"),
        ([("a", 1, 5), ("b", 5, 10)], 'band "b" overlaps the band before it'),
        ([("a", 1, 4), ("b", 5, 8)], "no band holds 9 to 10"),
        ([("a", 1, 4), ("b", 5, 12)], "the last band goes past 10"),
        ([("a", 0, 4), ("b", 5, 10)], 'band "a" starts below 1'),
        ([("a", 1, 4), ("b", 7, 5)], 'band "b" starts above where it ends'),
    ],
)
def test_bands_with_a_gap_or_overlap_are_refused_in_plain_words(
    tmp_path: Path, bands: list, problem: str
) -> None:
    path = _settings_file(tmp_path, bands)

    with pytest.raises(ValueError, match="example_a_orientation_survey.yaml isn't valid") as raised:
        read_orientation_settings(path)
    assert problem in str(raised.value)


def test_a_resource_with_no_label_shows_as_stored() -> None:
    assert orientation_settings().resource_label("Something new") == "Something new"


def test_the_settings_file_is_in_the_server_folder() -> None:
    assert SETTINGS_FILE.is_file()

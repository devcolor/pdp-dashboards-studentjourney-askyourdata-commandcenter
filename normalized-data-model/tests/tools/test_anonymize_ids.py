"""The college's ID anonymizer: a known answer shared with the browser version, and the CSV pass."""

import csv
import importlib.util
import re
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "anonymize_ids.py"
_spec = importlib.util.spec_from_file_location("anonymize_ids", TOOL)
anonymize_ids = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(anonymize_ids)

# Also in client_application/src/lib/anonymize.ts: the browser must give the same answer.
KNOWN_KEY, KNOWN_ID, KNOWN_ANSWER = "example-college-key", "0012345", "C8FD71490B068CB1E4114FCDA11E441A"


def test_matches_the_known_answer_and_ignores_surrounding_spaces() -> None:
    assert anonymize_ids.anonymize_id(KNOWN_KEY, KNOWN_ID) == KNOWN_ANSWER
    assert anonymize_ids.anonymize_id(f" {KNOWN_KEY}\n", f" {KNOWN_ID} ") == KNOWN_ANSWER


def test_passes_the_upload_check_and_differs_by_key() -> None:
    anonymized = anonymize_ids.anonymize_id(KNOWN_KEY, KNOWN_ID)
    assert re.fullmatch(r"[0-9A-F]{32}", anonymized)  # tutoring_participation's Student_GUID rule
    assert anonymize_ids.anonymize_id("another-college-key", KNOWN_ID) != anonymized


def test_new_keys_are_random_and_long() -> None:
    assert len(anonymize_ids.new_key()) == 64
    assert anonymize_ids.new_key() != anonymize_ids.new_key()


def test_a_file_keeps_everything_but_the_ids(tmp_path: Path) -> None:
    source = tmp_path / "raw.csv"
    source.write_text(
        '﻿Student_ID,program_name\n0012345,"Math Lab, evening"\n,Writing Center\n',
        encoding="utf-8",
    )
    output = tmp_path / "anonymized.csv"

    rows, blanks = anonymize_ids.anonymize_file(source, output, "Student_ID", KNOWN_KEY)

    with output.open(encoding="utf-8", newline="") as file:
        written = list(csv.reader(file))
    assert (rows, blanks) == (2, 1)
    assert written == [
        ["Student_GUID", "program_name"],
        [KNOWN_ANSWER, "Math Lab, evening"],
        ["", "Writing Center"],
    ]


def test_a_missing_column_stops_with_the_columns_it_has(tmp_path: Path) -> None:
    source = tmp_path / "raw.csv"
    source.write_text("ID,program_name\n1,Math Lab\n", encoding="utf-8")

    with pytest.raises(SystemExit, match="Its columns: ID, program_name"):
        anonymize_ids.anonymize_file(source, tmp_path / "out.csv", "Student_ID", KNOWN_KEY)

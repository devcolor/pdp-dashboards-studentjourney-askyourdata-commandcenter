"""Check a file's shape and every value against its dataset's rules (its source.yaml)."""

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.schemas.college_uploads import UploadColumn, UploadDataset, UploadIssue
from app.services.uploads.datasets import STUDENT_ID_COLUMN
from app.services.uploads.guidance import IssueList

# The written forms of a date and a date and time: a real one, such as 2025-02-28 or
# 2025-02-28T09:30, never 2025-02-30.
DATE_FORM = "YYYY-MM-DD"
DATETIME_FORM = "YYYY-MM-DDTHH:MM"
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_DATETIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?")
_INTEGER = re.compile(r"-?\d+")
_DECIMAL = re.compile(r"-?\d+(\.\d+)?")


def _is_date(value: str) -> bool:
    try:
        return bool(_DATE.fullmatch(value)) and date.fromisoformat(value) is not None
    except ValueError:
        return False


def _is_datetime(value: str) -> bool:
    try:
        return bool(_DATETIME.fullmatch(value)) and datetime.fromisoformat(value) is not None
    except ValueError:
        return False


def _number(n: int | float) -> str:
    """5 and 5.0 both read as 5."""
    return f"{n:g}"


def _check_number(column: UploadColumn, value: str, row: int, errors: IssueList) -> None:
    if column.type == "integer" and not _INTEGER.fullmatch(value):
        errors.add("integer", column.name, f"{column.name} isn't a whole number", row)
        return
    if column.type == "decimal" and not _DECIMAL.fullmatch(value):
        errors.add("decimal", column.name, f"{column.name} isn't a number", row)
        return
    number = Decimal(value)
    if column.minimum is not None and number < Decimal(str(column.minimum)):
        message = f"{column.name} is under {_number(column.minimum)}"
        errors.add("minimum", column.name, message, row)
    if column.maximum is not None and number > Decimal(str(column.maximum)):
        message = f"{column.name} is over {_number(column.maximum)}"
        errors.add("maximum", column.name, message, row)


def _check_value(column: UploadColumn, value: str, row: int, errors: IssueList) -> None:
    if not value:
        if column.required:
            errors.add("blank", column.name, f"{column.name} is blank", row)
        return
    if column.type in ("integer", "decimal"):
        _check_number(column, value, row, errors)
    elif column.type == "date" and not _is_date(value):
        message = f"{column.name} isn't a real date in the form {DATE_FORM}"
        errors.add("date", column.name, message, row)
    elif column.type == "datetime" and not _is_datetime(value):
        message = f"{column.name} isn't a real date and time in the form {DATETIME_FORM}"
        errors.add("datetime", column.name, message, row)
    if column.pattern and not re.fullmatch(column.pattern, value):
        if column.name == STUDENT_ID_COLUMN:
            message = f"{column.name} isn't an anonymized ID (32 hex characters)"
            errors.add("student_id_format", column.name, message, row)
        else:
            form = column.pattern_description or column.pattern
            message = f"{column.name} doesn't match the format {form}"
            errors.add("pattern", column.name, message, row)
    if column.allowed_values is not None:
        # A column with a separator holds one or more options per cell, each checked on its own.
        options = value.split(column.separator) if column.separator else [value]
        if any(option.strip() not in column.allowed_values for option in options):
            allowed = ", ".join(column.allowed_values)
            if column.separator:
                message = (
                    f"{column.name} has an option that isn't one of: {allowed}. Options are "
                    f"separated by {column.separator}"
                )
            else:
                message = f"{column.name} isn't one of: {allowed}"
            errors.add("allowed_values", column.name, message, row)


@dataclass
class CheckResult:
    rows: list[dict[str, str]]
    columns: list[str]
    errors: list[UploadIssue]
    warnings: list[UploadIssue]


def check_file(content: bytes, dataset: UploadDataset) -> CheckResult:
    """Check the file's shape and every value against the dataset's columns. No database needed."""
    descriptions = {column.name: column.description for column in dataset.columns}
    # What one row is, for the message about a repeated row: "One row per visit. Two rows with…"
    about = {
        "grain": f"{dataset.grain.rstrip('.')}. " if dataset.grain else "",
        "key": ", ".join(dataset.unique_key),
    }
    errors, warnings = IssueList(descriptions, about), IssueList(descriptions, about)
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        errors.add("encoding", None, "The file isn't UTF-8 text")
        return CheckResult([], [], errors.as_list(), [])

    reader = csv.DictReader(io.StringIO(decoded, newline=""))
    columns = [name.strip() for name in (reader.fieldnames or [])]
    if not columns:
        errors.add("empty", None, "The file is empty: it has no header row")
        return CheckResult([], [], errors.as_list(), [])
    reader.fieldnames = columns  # so a header with stray spaces still finds its columns

    for name in sorted({name for name in columns if columns.count(name) > 1}):
        errors.add("duplicate_column", name, f"The header names {name} more than once")
    expected = {column.name for column in dataset.columns}
    missing = [
        column.name for column in dataset.columns if column.required and column.name not in columns
    ]
    for name in missing:
        errors.add("missing_column", name, f"The column {name} is missing")
    for name in columns:
        if name not in expected:
            warnings.add("extra_column", name, f"{name} isn't one of {dataset.key}'s columns")

    rows = []
    seen_keys: set[tuple[str, ...]] = set()
    checked_columns = [column for column in dataset.columns if column.name in columns]
    key_columns = [name for name in dataset.unique_key if name in columns]
    for row_number, raw in enumerate(reader, start=2):  # row 1 is the header
        if None in raw:  # more cells than the header has names
            errors.add("extra_cells", None, "A row has more cells than the header", row_number)
        values = {name: (raw.get(name) or "").strip() for name in columns}
        rows.append(values)
        for column in checked_columns:
            _check_value(column, values[column.name], row_number, errors)
        if key_columns and len(key_columns) == len(dataset.unique_key):
            key = tuple(values[name].upper() for name in key_columns)
            if key in seen_keys:
                errors.add(
                    "duplicate_key",
                    None,
                    f"A row repeats an earlier row's {', '.join(dataset.unique_key)}",
                    row_number,
                )
            seen_keys.add(key)

    if not rows and not missing:
        errors.add("no_rows", None, "The file has a header but no rows")
    return CheckResult(rows, columns, errors.as_list(), warnings.as_list())

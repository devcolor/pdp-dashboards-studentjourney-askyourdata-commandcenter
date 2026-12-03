"""Why each kind of problem matters and how to fix it, so every issue in a report says both.

Issues give row numbers only, never values, so a report can't show a student's ID.
"""

from dataclasses import dataclass, field

from app.schemas.college_uploads import UploadIssue

# How many row numbers an issue lists before it just counts.
ROWS_SHOWN = 5

ASK_AN_ADMIN = "Ask an admin of this instance to"

# Why each rule matters and how to fix it. {column} and {description} are filled in for the column,
# {grain} and {key} for the dataset: what one row is, and the columns no two rows may share.
GUIDANCE: dict[str, tuple[str, str]] = {
    "encoding": (
        "The checks read the file as UTF-8 text; any other encoding garbles names and codes.",
        "In Excel, use File › Save As › CSV UTF-8, then upload the new file.",
    ),
    "empty": (
        "Without a header row, none of the dataset's columns can be found.",
        "Export the file again with its header row, then upload it.",
    ),
    "no_rows": (
        "There's nothing to load.",
        "Export the file again with its rows, then upload it.",
    ),
    "duplicate_column": (
        "Two columns with the same name make it unclear which value to load.",
        "Rename or remove one of the {column} columns, then upload again.",
    ),
    "missing_column": (
        "Every row needs {column} before it can be loaded and joined. It holds: {description}",
        "Add a {column} column, spelled exactly like that (capitals count), then upload again.",
    ),
    "extra_column": (
        "Only the dataset's own columns are loaded, so this one is left out.",
        "Nothing to do. To stop this warning, remove the column or check it isn't a misspelling.",
    ),
    "extra_cells": (
        "A row has more values than the header has names, usually a comma inside a value.",
        "Put quotes around any value that contains a comma, then upload again.",
    ),
    "blank": (
        "Every row needs {column}. It holds: {description}",
        "Fill in {column} on the rows listed, or remove those rows, then upload again.",
    ),
    "pattern": (
        "{column} has a fixed format so it can be matched to PDP. It holds: {description}",
        "Correct {column} on the rows listed, then upload again.",
    ),
    "student_id_format": (
        "Student_GUID must be the college's anonymized ID: 32 hex characters, made from its real "
        "student ID with a key only the college holds. A value in another format may be a real "
        "student ID, which must never leave the college, so this file's contents weren't kept.",
        "Anonymize the IDs first, with the college's key: in the upload form, choose \"Real "
        'student IDs: anonymize them here first", or run the anonymize_ids script on your own '
        "computer (normalized-data-model/tools/anonymize_ids.py). Then upload again.",
    ),
    "allowed_values": (
        "Only the listed values are counted the same way across files and years.",
        "Change {column} on the rows listed to one of the values, exactly (capitals count).",
    ),
    "integer": (
        "{column} is counted, so it must be a whole number.",
        "Write {column} as digits only, like 3, on the rows listed, then upload again.",
    ),
    "decimal": (
        "{column} is a number, so it's stored as one and can be averaged.",
        "Write {column} as digits with a decimal point if needed, like 3.75, on the rows listed, "
        "then upload again.",
    ),
    "minimum": (
        "A value under the minimum isn't a real record of {column}.",
        "Correct {column} on the rows listed, or remove those rows, then upload again.",
    ),
    "maximum": (
        "A value over the maximum isn't a real record of {column}. It holds: {description}",
        "Correct {column} on the rows listed, or remove those rows, then upload again.",
    ),
    "date": (
        "{column} is stored as a date, so it can be compared and counted by term. It holds: "
        "{description}",
        "Write {column} as year-month-day, like 2025-02-28, on the rows listed, and check the day "
        "exists in that month. Then upload again.",
    ),
    "datetime": (
        "{column} is stored as a date and time, in the college's local time. It holds: "
        "{description}",
        "Write {column} as year-month-day, a T, then hours and minutes on a 24-hour clock, like "
        "2025-02-28T14:30, on the rows listed. Then upload again.",
    ),
    "duplicate_key": (
        "{grain}Two rows with the same {key} make it unclear which is right.",
        "Keep one row for each {key}: remove the repeats on the rows listed, or merge each into "
        "the earlier row it repeats. Then upload again.",
    ),
    "match": (
        "Rows whose Student_GUID isn't a PDP student of the college can't be joined to outcomes.",
        "Check the college chosen is right, and that the IDs were made with this college's key.",
    ),
    "match_skipped": (
        "This instance has no PDP data loaded, so IDs couldn't be checked against students.",
        f"{ASK_AN_ADMIN} load the PDP data (mise run api:seed). Nothing to change in the file.",
    ),
    "table_missing": (
        "The file passed, but the table it loads into doesn't exist yet in this instance, so "
        "nothing was loaded and the file wasn't filed as accepted.",
        f"{ASK_AN_ADMIN} run the database migrations (mise run api:migrate), then upload the "
        "same file again.",
    ),
}


def issue(
    rule: str,
    message: str,
    column: str | None = None,
    description: str = "",
    count: int = 1,
    rows: list[int] | None = None,
    dataset: dict[str, str] | None = None,
) -> UploadIssue:
    """An issue with its why and fix, filled in for the column and the dataset."""
    why, fix = GUIDANCE[rule]
    values = {
        "column": column or "",
        "description": description.rstrip(".") + ".",
        "grain": "",
        "key": "",
        **(dataset or {}),
    }
    return UploadIssue(
        rule=rule,
        column=column,
        message=message,
        why=why.format(**values),
        fix=fix.format(**values),
        count=count,
        rows=rows or [],
    )


@dataclass
class IssueList:
    """Issues collected while reading, one per (rule, column), each counting its rows."""

    descriptions: dict[str, str]
    dataset: dict[str, str] = field(default_factory=dict)
    found: dict[tuple[str, str | None], UploadIssue] = field(default_factory=dict)

    def add(self, rule: str, column: str | None, message: str, row: int | None = None) -> None:
        existing = self.found.get((rule, column))
        if existing is None:
            self.found[(rule, column)] = issue(
                rule,
                message,
                column,
                self.descriptions.get(column or "", ""),
                rows=[row] if row else [],
                dataset=self.dataset,
            )
            return
        existing.count += 1
        if row and len(existing.rows) < ROWS_SHOWN:
            existing.rows.append(row)

    def as_list(self) -> list[UploadIssue]:
        return list(self.found.values())

"""Make the readable PDP dictionaries from their JSON source.

data/dictionaries/pdp_*_dictionary.json are the source: PDP's definitions, one entry per field, with the
columns of our synthetic data each one covers. This writes, from them:

- arf_*_data_dictionary.md: the same definitions to read, one section per field.
- column_lookup.csv: one row per column of our data, with its dictionary name and description, for
  looking a column up quickly.

Edit the JSON, never the Markdown or the CSV. Uses only the Python standard library.

    python scripts/dictionaries.py          # write them (also: mise run data:dictionaries)
    python scripts/dictionaries.py --check  # fail if they don't match the JSON (part of mise run data:check)
"""

from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DICTIONARIES = ROOT / "data" / "dictionaries"
MANIFEST = ROOT / "data" / "manifest.json"
SOURCES = ["pdp_cohort_dictionary.json", "pdp_course_dictionary.json", "pdp_financial_aid_dictionary.json"]


def load(name: str) -> dict:
    return json.loads((DICTIONARIES / name).read_text(encoding="utf-8"))


def markdown(dictionary: dict, source: str) -> str:
    """One dictionary as Markdown: a title, then each field's name, definition and our columns."""
    lines = [
        f"## {dictionary['title']}",
        "",
        f"<!-- Made from {source} by scripts/dictionaries.py. Edit the JSON, then run `mise run data:dictionaries`. -->",
        "",
    ]
    for field in dictionary["fields"]:
        lines += [field["name"], ""]
        for block in field["definition"]:
            if block["type"] == "text":
                lines += [block["text"], ""]
            else:
                lines += [f"- {item}" for item in block["items"]] + [""]
        columns = ", ".join(f"`{column['name']}`" for column in field["columns"])
        if columns:
            lines += [f"*In our data:* {columns}", ""]
    return "\n".join(lines).rstrip() + "\n"


def lookup_csv(dictionaries: list[dict]) -> str:
    """column_lookup.csv: every column of our data, in the order the data files have them."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["file", "column_in_csv", "dictionary_name", "description"])
    for dictionary in dictionaries:
        if not dictionary.get("our_file"):
            continue
        by_column = {column["name"]: (field, column) for field in dictionary["fields"] for column in field["columns"]}
        for name in manifest[dictionary["our_file"]]["column_names"]:
            if name not in by_column:
                sys.exit(f"{dictionary['our_file']} has a column, {name}, that no field in {dictionary['id']} covers.")
            field, column = by_column[name]
            dictionary_name = "" if field.get("source") == "our_data" else field["name"]
            writer.writerow([Path(dictionary["our_file"]).name, name, dictionary_name, column.get("note") or summary(field)])
    return out.getvalue()


def summary(field: dict) -> str:
    """A field's description in one line: its first sentence and, when that ends in a colon, the list after it."""
    blocks = field["definition"]
    # A subtitle (a short line with no full stop) isn't the description.
    at = next((i for i, block in enumerate(blocks) if block["type"] == "text" and block["text"].rstrip()[-1:] in ".:*)"), 0)
    if not blocks:
        return ""
    text = blocks[at]["text"] if blocks[at]["type"] == "text" else "; ".join(blocks[at]["items"])
    following = blocks[at + 1] if at + 1 < len(blocks) else None
    if text.endswith(":") and following and following["type"] == "list":
        text += " " + "; ".join(following["items"]) + "."
    return text


def outputs() -> dict[Path, str]:
    dictionaries = [load(name) for name in SOURCES]
    files = {DICTIONARIES / d["markdown"]: markdown(d, source) for d, source in zip(dictionaries, SOURCES)}
    files[DICTIONARIES / "column_lookup.csv"] = lookup_csv(dictionaries)
    return files


def main() -> None:
    check = "--check" in sys.argv[1:]
    stale = []
    for path, text in outputs().items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == text:
            continue
        if check:
            stale.append(path.relative_to(ROOT))
        else:
            path.write_text(text, encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)}")
    if stale:
        names = ", ".join(str(path) for path in stale)
        sys.exit(f"Out of date with the JSON: {names}. Run `mise run data:dictionaries`.")
    if check:
        print("The dictionaries' Markdown and column_lookup.csv match their JSON.")


if __name__ == "__main__":
    main()

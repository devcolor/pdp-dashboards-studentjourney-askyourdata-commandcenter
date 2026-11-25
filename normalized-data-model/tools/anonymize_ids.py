"""Replace a CSV's real student IDs with anonymized ones, on the college's own computer.

A college runs this before sending any file (PDP cohort, PDP course, tutoring...), so real student
IDs never leave it. Each ID becomes a keyed hash: HMAC-SHA256 of the ID with the college's secret
key, as the first 32 hex characters in capitals. The same ID and key always give the same result,
so every file the college sends still joins; without the key, nobody can turn one back into an ID.

Only Python's standard library, so it runs anywhere Python 3.10+ does, with nothing to install.

    # Once: make the college's key. Keep it safe and never send it; the same key, always.
    python3 anonymize_ids.py new-key college.key

    # Every file: the ID column is renamed Student_GUID unless --keep-name is given.
    python3 anonymize_ids.py anonymize tutoring_raw.csv tutoring.csv \\
        --column Student_ID --key-file college.key

The app's upload form (Analyst Workspace › Data Uploads) does the same in the browser before a file
is sent, and the app's generated colleges use the same hash: the same ID and key give the same
result everywhere (test_anonymize_ids.py holds the known answer they share).
"""

import argparse
import csv
import hashlib
import hmac
import os
import secrets
import sys
from pathlib import Path

ANONYMIZED_COLUMN = "Student_GUID"
ANONYMIZED_LENGTH = 32
KEY_BYTES = 32


def anonymize_id(key: str, student_id: str) -> str:
    """The anonymized ID: HMAC-SHA256 of the trimmed ID, keyed by the trimmed key text."""
    digest = hmac.new(key.strip().encode(), student_id.strip().encode(), hashlib.sha256)
    return digest.hexdigest()[:ANONYMIZED_LENGTH].upper()


def new_key() -> str:
    """A new random key: 32 bytes as 64 hex characters."""
    return secrets.token_hex(KEY_BYTES)


def read_key(path: Path) -> str:
    key = path.read_text(encoding="utf-8").strip()
    if not key:
        sys.exit(f"{path} is empty. Make a key with: python3 anonymize_ids.py new-key {path}")
    return key


def anonymize_file(
    source: Path, output: Path, column: str, key: str, rename: bool = True
) -> tuple[int, int]:
    """Write `output`: `source` with `column`'s IDs anonymized. Returns (rows, blank IDs)."""
    with source.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        header = next(reader, None)
        if header is None:
            sys.exit(f"{source} is empty.")
        if column not in header:
            sys.exit(f"{source} has no column {column!r}. Its columns: {', '.join(header)}")
        index = header.index(column)
        rows, blanks = [], 0
        for row in reader:
            if index < len(row) and row[index].strip():
                row[index] = anonymize_id(key, row[index])
            else:
                blanks += 1
            rows.append(row)

    if rename:
        header[index] = ANONYMIZED_COLUMN
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)
    return len(rows), blanks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)

    make = commands.add_parser("new-key", help="Make the college's secret key, once.")
    make.add_argument("key_file", type=Path)

    run = commands.add_parser("anonymize", help="Anonymize one CSV's ID column.")
    run.add_argument("source", type=Path, help="The CSV with real IDs. It isn't changed.")
    run.add_argument("output", type=Path, help="Where to write the anonymized CSV.")
    run.add_argument("--column", required=True, help="The column holding real student IDs.")
    run.add_argument("--key-file", required=True, type=Path, help="The college's key file.")
    run.add_argument(
        "--keep-name", action="store_true", help=f"Don't rename the column {ANONYMIZED_COLUMN}."
    )
    args = parser.parse_args()

    if args.command == "new-key":
        if args.key_file.exists():
            sys.exit(f"{args.key_file} already exists. A college keeps one key; don't replace it.")
        args.key_file.write_text(new_key() + "\n", encoding="utf-8")
        os.chmod(args.key_file, 0o600)  # readable by you only
        print(f"Wrote a new key to {args.key_file}. Keep it safe, back it up, and never send it.")
        return

    if args.source.resolve() == args.output.resolve():
        sys.exit("Write to a new file, so the original stays as it was.")
    rows, blanks = anonymize_file(
        args.source, args.output, args.column, read_key(args.key_file), not args.keep_name
    )
    print(f"Anonymized {rows - blanks:,} of {rows:,} rows into {args.output}.")
    if blanks:
        print(f"{blanks:,} rows had no ID and were left blank; the upload check will list them.")


if __name__ == "__main__":
    main()

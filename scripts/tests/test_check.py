"""Tests for scripts/check.py (mise run data:check): run it on throwaway trees and read its exit code and output.

mise run release:test
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "check.py"

# 3 data rows, 2 columns.
CSV = "id,term\n1,FALL\n2,FALL\n3,SPRING\n"

ROOT_README = """# Kit

| File | Rows | Columns | What it is |
| --- | ---: | ---: | --- |
| [tiny.csv](data/raw/tiny.csv) | 3 | 2 | A tiny file |
"""


def data_readme(rows: str, columns: str) -> str:
    # data/README.md links relative to data/, as GitHub resolves them.
    return f"""# Data

| File | Rows | Columns | What it is |
| --- | ---: | ---: | --- |
| [tiny.csv](raw/tiny.csv) | {rows} | {columns} | A tiny file |
"""


def make_tree(root: Path, data_readme_text: str | None) -> Path:
    """A tree with one raw file, its manifest and a README table that matches it."""
    (root / "scripts").mkdir(parents=True)
    shutil.copy2(SCRIPT, root / "scripts" / "check.py")
    (root / "data" / "raw").mkdir(parents=True)
    (root / "data" / "raw" / "tiny.csv").write_text(CSV, encoding="utf-8")
    (root / "README.md").write_text(ROOT_README, encoding="utf-8")
    if data_readme_text is not None:
        (root / "data" / "README.md").write_text(data_readme_text, encoding="utf-8")
    run_check(root, "--update")
    return root


def run_check(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(root / "scripts" / "check.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_passes_when_both_readme_tables_match_the_files(tmp_path):
    root = make_tree(tmp_path, data_readme("3", "2"))

    result = run_check(root)

    assert result.returncode == 0, result.stdout


def test_fails_when_data_readme_counts_disagree_with_the_files(tmp_path):
    root = make_tree(tmp_path, data_readme("4", "2"))

    result = run_check(root)

    assert result.returncode == 1
    assert "data/README.md" in result.stdout
    assert "data/raw/tiny.csv" in result.stdout


def test_fails_when_data_readme_has_no_row_for_a_file(tmp_path):
    root = make_tree(tmp_path, "# Data\n\nNo table here.\n")

    result = run_check(root)

    assert result.returncode == 1
    assert "data/README.md" in result.stdout


def test_fails_when_data_readme_is_missing(tmp_path):
    root = make_tree(tmp_path, None)

    result = run_check(root)

    assert result.returncode == 1
    assert "data/README.md: missing" in result.stdout

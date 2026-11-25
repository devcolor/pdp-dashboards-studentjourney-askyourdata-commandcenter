"""Check the tree is safe to publish.

Exit 0 means every check passed. Otherwise it lists every failure, not just the first, and exits 1.

    python scripts/release_check.py               # this repository (also: mise run release:check)
    python scripts/release_check.py --root PATH   # another tree

Needs git (the tree must be a git repository) and gitleaks on PATH. Otherwise stdlib only.

Binary files (a NUL byte in the first 8 KB) are checked by path and by gitleaks, not by content.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Real institutions, private repositories and personal infrastructure that must not ship.
FORBIDDEN_NAMES = re.compile(
    r"lltc|uttc|leech|united tribes|aihec|kisha/playground|pdp-datathon-starter|vercel",
    re.IGNORECASE,
)

# Links to internal tools, which a reader outside the team can't open. The domain must stand
# alone (any subdomain allowed), so `notslack.com` and `nn.Linear.apply` don't match.
PRIVATE_LINKS = re.compile(
    r"(?<![\w-])(?:[\w-]+\.)*"
    r"(?:slack\.com|drive\.google\.com|docs\.google\.com|linear\.app|granola\.(?:ai|so))"
    r"(?![\w.-])\S*",
    re.IGNORECASE,
)

# The adoption kit every release carries.
REQUIRED_FILES = [
    "README.md",
    "LICENSE",
    ".env.example",
    "data/README.md",
    "docs/architecture.md",
    "docs/known-issues.md",
]

# The README must say, in its first few non-blank lines after the title, that nobody maintains it.
# Matches "Status: not maintained", "**Status:** not maintained" and "> **Status: not maintained**".
STATUS_NOTICE = re.compile(r"status\W*not maintained", re.IGNORECASE)
STATUS_NOTICE_WITHIN = 3

# These files hold the patterns above and fixtures that trip them, so the name and link scans
# skip them. gitleaks still scans them.
SCAN_EXEMPT = {"scripts/release_check.py", "scripts/tests/test_release_check.py"}


def publishable_files(root: Path) -> list[str]:
    """Every file `git add -A` would publish: tracked, plus untracked files not gitignored."""
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return sorted(name for name in set(listed.split("\0")) if name and (root / name).is_file())


def read_text(path: Path) -> str | None:
    """The file's text, or None for a binary file."""
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def check_contents(root: Path, files: list[str], failures: list[str]) -> None:
    """Forbidden names in paths and lines, and private links in lines."""
    for name in files:
        if name in SCAN_EXEMPT:
            continue
        if match := FORBIDDEN_NAMES.search(name):
            failures.append(f"{name}: forbidden name {match.group(0)!r} in the file's path")
        text = read_text(root / name)
        if text is None:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for match in FORBIDDEN_NAMES.finditer(line):
                failures.append(f"{name}:{number}: forbidden name {match.group(0)!r}")
            for match in PRIVATE_LINKS.finditer(line):
                failures.append(f"{name}:{number}: link to an internal tool {match.group(0)!r}")


def check_required_files(files: list[str], failures: list[str]) -> None:
    """Checked against what would be published, so a gitignored file still counts as missing."""
    for name in REQUIRED_FILES:
        if name not in files:
            failures.append(f"{name}: required file is missing")


def check_status_notice(root: Path, files: list[str], failures: list[str]) -> None:
    if "README.md" not in files:
        return  # reported by check_required_files
    lines = [line for line in (read_text(root / "README.md") or "").splitlines() if line.strip()]
    title = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
    under_title = lines[title + 1 : title + 1 + STATUS_NOTICE_WITHIN] if title is not None else []
    if not any(STATUS_NOTICE.search(line) for line in under_title):
        failures.append(
            "README.md: no 'Status: not maintained' notice in the first"
            f" {STATUS_NOTICE_WITHIN} lines after the title"
        )


def check_gitleaks(root: Path, files: list[str], failures: list[str]) -> None:
    """Run gitleaks over a copy of the publishable files, skipping node_modules, .venv and the like.

    A .gitleaksignore or .gitleaks.toml at the root is copied with the rest and applies as usual.
    """
    gitleaks = shutil.which("gitleaks")
    if gitleaks is None:
        failures.append(
            "gitleaks is not installed, so the tree was not scanned for secrets: https://github.com/gitleaks/gitleaks#installing"
        )
        return
    with tempfile.TemporaryDirectory() as scratch:
        tree = Path(scratch) / "tree"
        for name in files:
            target = tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / name, target)
        report = Path(scratch) / "report.json"
        result = subprocess.run(
            [
                gitleaks,
                "dir",
                ".",
                "--no-banner",
                "--redact",
                "--exit-code",
                "0",
                "--report-format",
                "json",
                "--report-path",
                str(report),
            ],
            check=False,
            cwd=tree,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0 or not report.exists():
            failures.append(f"gitleaks could not run: {result.stderr.strip() or result.returncode}")
            return
        for finding in json.loads(report.read_text(encoding="utf-8") or "[]"):
            failures.append(
                f"{finding['File']}:{finding['StartLine']}: gitleaks {finding['RuleID']}"
                f" (fingerprint {finding['Fingerprint']})"
            )


def check(root: Path) -> list[str]:
    failures: list[str] = []
    try:
        files = publishable_files(root)
    except subprocess.CalledProcessError:
        return [
            f"{root}: not a git repository, so there's no way to tell which files would publish"
        ]
    check_contents(root, files, failures)
    check_required_files(files, failures)
    check_status_notice(root, files, failures)
    check_gitleaks(root, files, failures)
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root", type=Path, default=ROOT, help="tree to check (default: this repository)"
    )
    root = parser.parse_args(argv).root.resolve()

    failures = check(root)
    if not failures:
        print("Release check passed.")
        return 0
    for failure in failures:
        print(failure)
    print(f"\nRelease check failed: {len(failures)} problem(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())

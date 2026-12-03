"""Tests for scripts/release_check.py: run it on throwaway trees and read its exit code and output.

mise run release:test
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "release_check.py"

CLEAN_README = """# Example Kit

**Status:** not maintained. Nobody answers issues or merges pull requests.

What the kit does.
"""

# Written out again here, not imported, so the tests check the spec, not the script's own list.
REQUIRED = [
    "LICENSE",
    ".env.example",
    "data/README.md",
    "docs/architecture.md",
    "docs/known-issues.md",
]

needs_gitleaks = pytest.mark.skipif(
    shutil.which("gitleaks") is None, reason="gitleaks is not installed"
)


def make_tree(root: Path) -> Path:
    """A tree that passes every check: required files, status notice, nothing forbidden."""
    for name in REQUIRED:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"Placeholder for {name}.\n", encoding="utf-8")
    (root / "README.md").write_text(CLEAN_README, encoding="utf-8")
    (root / "app.py").write_text('print("hello")\n', encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


def run_check(root: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


@needs_gitleaks
def test_a_clean_tree_passes(tmp_path):
    result = run_check(make_tree(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "planted",
    [
        "LLTC",
        "uttc",
        "Leech Lake",
        "United Tribes",
        "AIHEC",
        "kisha/Playground",
        "pdp-datathon-starter",
        "Vercel",
    ],
)
def test_a_forbidden_name_fails_with_its_file_and_line(tmp_path, planted):
    root = make_tree(tmp_path)
    (root / "docs" / "notes.md").write_text(
        f"Line one.\nBuilt with {planted} in mind.\n", encoding="utf-8"
    )

    result = run_check(root)

    assert result.returncode == 1
    assert "docs/notes.md:2" in result.stdout


@pytest.mark.parametrize(
    "link",
    [
        "https://devcolor.slack.com/archives/C123",
        "https://drive.google.com/drive/folders/abc",
        "https://docs.google.com/document/d/abc/edit",
        "https://linear.app/team/issue/ABC-1",
        "https://notes.granola.ai/d/abc",
    ],
)
def test_a_private_link_fails_with_its_file_and_line(tmp_path, link):
    root = make_tree(tmp_path)
    (root / "docs" / "notes.md").write_text(f"See [the notes]({link}).\n", encoding="utf-8")

    result = run_check(root)

    assert result.returncode == 1
    assert "docs/notes.md:1" in result.stdout


@pytest.mark.parametrize("required", REQUIRED)
def test_a_removed_required_file_fails(tmp_path, required):
    root = make_tree(tmp_path)
    (root / required).unlink()

    result = run_check(root)

    assert result.returncode == 1
    assert f"{required}: required file is missing" in result.stdout


@pytest.mark.parametrize(
    "readme",
    [
        "# Example Kit\n\nWhat the kit does.\n",
        "# Example Kit\n\nWhat the kit does.\n\nMore.\n\nAnd more.\n\nStatus: not maintained.\n",
    ],
    ids=["no notice", "notice too far down"],
)
def test_a_readme_without_the_status_notice_under_its_title_fails(tmp_path, readme):
    root = make_tree(tmp_path)
    (root / "README.md").write_text(readme, encoding="utf-8")

    result = run_check(root)

    assert result.returncode == 1
    assert "README.md: no 'Status: not maintained' notice" in result.stdout


def test_a_missing_readme_fails(tmp_path):
    root = make_tree(tmp_path)
    (root / "README.md").unlink()

    result = run_check(root)

    assert result.returncode == 1
    assert "README.md: required file is missing" in result.stdout


@needs_gitleaks
def test_a_gitleaks_finding_fails_with_its_file_and_line(tmp_path):
    root = make_tree(tmp_path)
    # Built at run time so this file itself holds no token for gitleaks to find.
    token = "ghp_" + "8xKq2Lm9Vz4Rt7Yw1Bn5Cd3Fg6Hj0PsQaZe"
    (root / "config.py").write_text(f'import os\n\nGITHUB_TOKEN = "{token}"\n', encoding="utf-8")

    result = run_check(root)

    assert result.returncode == 1
    assert "config.py:3: gitleaks" in result.stdout
    assert token not in result.stdout


def test_a_tree_fails_and_says_so_when_gitleaks_is_not_installed(tmp_path):
    root = make_tree(tmp_path)
    bin_dir = tmp_path.parent / f"{tmp_path.name}-bin"
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(shutil.which("git"))

    result = run_check(root, env={**os.environ, "PATH": str(bin_dir)})

    assert result.returncode == 1
    assert "gitleaks is not installed" in result.stdout


def test_every_failure_is_listed_not_just_the_first(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "notes.md").write_text(
        "Hosted on Vercel.\nAlso on vercel.\n", encoding="utf-8"
    )
    (root / "LICENSE").unlink()

    result = run_check(root)

    assert result.returncode == 1
    assert "docs/notes.md:1" in result.stdout
    assert "docs/notes.md:2" in result.stdout
    assert "LICENSE: required file is missing" in result.stdout


def test_the_check_and_its_test_are_not_flagged_for_their_own_pattern_lists(tmp_path):
    root = make_tree(tmp_path)
    for exempt in ["scripts/release_check.py", "scripts/tests/test_release_check.py"]:
        (root / exempt).parent.mkdir(parents=True, exist_ok=True)
        (root / exempt).write_text(
            'NAMES = "vercel|aihec"\nLINK = "https://linear.app/x"\n', encoding="utf-8"
        )

    result = run_check(root)

    assert "release_check.py" not in result.stdout


@pytest.mark.parametrize(
    "line",
    ["x = nn.Linear.apply(f)", "See notslack.com for details.", "Linear algebra and Slack time."],
)
def test_text_that_only_resembles_an_internal_tool_link_is_not_flagged(tmp_path, line):
    root = make_tree(tmp_path)
    (root / "docs" / "notes.md").write_text(f"{line}\n", encoding="utf-8")

    result = run_check(root)

    assert "docs/notes.md" not in result.stdout


def test_a_tree_that_is_not_a_git_repository_fails_with_a_message(tmp_path):
    root = make_tree(tmp_path)
    shutil.rmtree(root / ".git")

    result = run_check(root)

    assert result.returncode == 1
    assert "not a git repository" in result.stdout
    assert "Traceback" not in result.stderr

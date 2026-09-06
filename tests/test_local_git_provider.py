from pathlib import Path
import subprocess
import sys

import pytest

from code_review_agent.domain import ReviewMode
from code_review_agent.providers.local_git import LocalGitProvider, LocalRepositoryError
from code_review_agent.settings import Settings


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    repo = tmp_path / "allowed" / "project"
    repo.mkdir(parents=True)
    git(repo, "init")
    git(repo, "config", "user.email", "reviewer@example.test")
    git(repo, "config", "user.name", "Reviewer")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("value = 1\n", encoding="utf-8")
    (repo / "README.md").write_text("title\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "initial")
    return repo


def provider_for(root: Path) -> LocalGitProvider:
    return LocalGitProvider(Settings(allowed_roots=(root,)))


def test_working_tree_snapshot_parses_changed_file_and_added_lines(repository: Path):
    """Omitting working-tree diff collection must make this snapshot empty."""
    (repository / "src" / "app.py").write_text("value = 1\nvalue += 1\n", encoding="utf-8")

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.CHANGESET
    )

    assert snapshot.mode is ReviewMode.CHANGESET
    assert [file.path for file in snapshot.files] == ["src/app.py"]
    assert snapshot.files[0].hunks[0].added_lines == (2,)
    assert "+value += 1" in snapshot.files[0].patch


def test_working_tree_snapshot_includes_staged_and_unstaged_edits(repository: Path):
    """Using only `git diff` omits the already-staged replacement."""
    source = repository / "src" / "app.py"
    source.write_text("value = 2\n", encoding="utf-8")
    git(repository, "add", "src/app.py")
    source.write_text("value = 2\nvalue += 1\n", encoding="utf-8")

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.CHANGESET
    )

    assert snapshot.files[0].hunks[0].added_lines == (1, 2)
    assert "+value = 2" in snapshot.files[0].patch
    assert "+value += 1" in snapshot.files[0].patch


def test_working_tree_snapshot_includes_normal_repository_untracked_files(repository: Path):
    """Ignoring Git's untracked listing would drop this new review file."""
    (repository / "src" / "new_file.py").write_text("answer = 42\n", encoding="utf-8")

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.CHANGESET
    )

    assert [file.path for file in snapshot.files] == ["src/new_file.py"]
    assert snapshot.files[0].hunks[0].added_lines == (1,)
    assert "+answer = 42" in snapshot.files[0].patch


def test_unborn_repository_snapshot_includes_untracked_file_without_head(tmp_path: Path):
    """Always diffing HEAD makes a newly initialized repository unusable."""
    repository = tmp_path / "allowed" / "unborn"
    repository.mkdir(parents=True)
    git(repository, "init")
    (repository / "first.py").write_text("first = True\n", encoding="utf-8")

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.CHANGESET
    )

    assert [file.path for file in snapshot.files] == ["first.py"]
    assert snapshot.files[0].hunks[0].added_lines == (1,)
    assert snapshot.files[0].patch.startswith("diff --git a/first.py b/first.py\n")


def test_working_tree_diff_does_not_run_a_configured_textconv(repository: Path):
    """Removing --no-textconv would let a repository-configured program run."""
    marker = repository / "textconv-ran.txt"
    command = repository / "textconv.py"
    command.write_text(
        "from pathlib import Path\n"
        "import sys\n"
        f"Path({marker.as_posix()!r}).write_text('ran', encoding='utf-8')\n"
        "print(Path(sys.argv[-1]).read_text(encoding='utf-8'))\n",
        encoding="utf-8",
    )
    (repository / ".gitattributes").write_text("secret.txt diff=unsafe\n", encoding="utf-8")
    (repository / "secret.txt").write_text("before\n", encoding="utf-8")
    git(repository, "add", ".gitattributes", "secret.txt")
    git(repository, "commit", "-m", "configure unsafe text conversion")
    git(
        repository,
        "config",
        "diff.unsafe.textconv",
        f'"{Path(sys.executable).as_posix()}" "{command.as_posix()}"',
    )
    (repository / "secret.txt").write_text("after\n", encoding="utf-8")

    provider_for(repository.parent).snapshot(repository, mode=ReviewMode.CHANGESET)

    assert not marker.exists()


def test_base_and_head_refs_produce_a_changeset_snapshot(repository: Path):
    """Ignoring explicit refs would incorrectly return an empty snapshot."""
    base = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repository, check=True, capture_output=True, text=True
    ).stdout.strip()
    (repository / "README.md").write_text("title\nmore\n", encoding="utf-8")
    git(repository, "add", "README.md")
    git(repository, "commit", "-m", "update readme")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repository, check=True, capture_output=True, text=True
    ).stdout.strip()

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.CHANGESET, base_ref=base, head_ref=head
    )

    assert [file.path for file in snapshot.files] == ["README.md"]
    assert snapshot.files[0].hunks[0].added_lines == (2,)


def test_maintenance_listing_skips_generated_and_vendor_files(repository: Path):
    """Removing path exclusions must expose generated and vendor files."""
    (repository / "vendor").mkdir()
    (repository / "vendor" / "library.py").write_text("x = 1\n", encoding="utf-8")
    (repository / "src" / "generated.min.js").write_text("x=1", encoding="utf-8")
    git(repository, "add", ".")
    git(repository, "commit", "-m", "add ignored review paths")

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.MAINTENANCE
    )

    assert [file.path for file in snapshot.files] == ["README.md", "src/app.py"]


def test_maintenance_listing_skips_binary_files(repository: Path):
    """Dropping binary detection would offer NUL-containing files for review."""
    (repository / "assets").mkdir()
    (repository / "assets" / "logo.bin").write_bytes(b"\x89PNG\r\n\x00binary")
    git(repository, "add", "assets/logo.bin")
    git(repository, "commit", "-m", "add binary asset")

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.MAINTENANCE
    )

    assert "assets/logo.bin" not in [file.path for file in snapshot.files]
    assert "assets/logo.bin" in snapshot.skipped_files


def test_changeset_applies_file_count_diff_line_and_file_size_limits(repository: Path):
    """Removing any source limits can exceed the bounded review contract."""
    for index in range(81):
        (repository / "src" / f"small_{index:03}.py").write_text("x = 1\n", encoding="utf-8")
    (repository / "src" / "too_large.py").write_text("x" * 1_000_001, encoding="utf-8")
    (repository / "src" / "too_many_lines.py").write_text("".join("x\n" for _ in range(6_001)), encoding="utf-8")
    git(repository, "add", "src")

    snapshot = provider_for(repository.parent).snapshot(
        repository, mode=ReviewMode.CHANGESET
    )

    assert len(snapshot.files) == 80
    assert "src/small_080.py" in snapshot.skipped_files
    assert "src/too_large.py" not in snapshot.skipped_files
    assert "src/too_many_lines.py" not in snapshot.skipped_files


@pytest.mark.parametrize("candidate", ["../outside", "not-a-repository"])
def test_rejects_traversal_missing_repo_and_paths_outside_allowed_roots(
    repository: Path, tmp_path: Path, candidate: str
):
    """Removing containment or .git validation would accept this untrusted path."""
    outside = tmp_path / "outside"
    outside.mkdir(exist_ok=True)
    path = outside if candidate == "../outside" else repository.parent / candidate

    with pytest.raises(LocalRepositoryError):
        provider_for(repository.parent).snapshot(path, mode=ReviewMode.MAINTENANCE)

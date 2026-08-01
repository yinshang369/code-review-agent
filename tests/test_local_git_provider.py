from pathlib import Path
import subprocess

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

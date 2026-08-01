import httpx
import pytest

from code_review_agent.domain import ReviewMode
from code_review_agent.providers.github import GitHubProvider, GitHubProviderError
from code_review_agent.settings import Settings


def github_transport(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/repos/acme/widgets/pulls/42":
        return httpx.Response(
            200,
            json={
                "number": 42,
                "base": {"sha": "base-sha", "ref": "main", "repo": {"full_name": "acme/widgets"}},
                "head": {"sha": "head-sha", "ref": "feature", "repo": {"full_name": "acme/widgets"}},
                "html_url": "https://github.com/acme/widgets/pull/42",
            },
        )
    if request.url.path == "/repos/acme/widgets/pulls/42/files":
        return httpx.Response(
            200,
            json=[
                {
                    "sha": "file-sha",
                    "filename": "src/app.py",
                    "status": "modified",
                    "additions": 1,
                    "deletions": 0,
                    "changes": 1,
                    "blob_url": "https://github.com/acme/widgets/blob/head-sha/src/app.py",
                    "raw_url": "https://raw.githubusercontent.com/acme/widgets/head-sha/src/app.py",
                    "contents_url": "https://api.github.com/repos/acme/widgets/contents/src/app.py?ref=head-sha",
                    "patch": "@@ -1 +1,2 @@\n value = 1\n+value += 1\n",
                }
            ],
        )
    if request.url.path == "/repos/acme/widgets/git/trees/head-sha":
        assert request.url.params["recursive"] == "1"
        return httpx.Response(
            200,
            json={
                "sha": "head-sha",
                "url": "https://api.github.com/repos/acme/widgets/git/trees/head-sha",
                "truncated": False,
                "tree": [
                    {
                        "path": "src/app.py",
                        "mode": "100644",
                        "type": "blob",
                        "sha": "file-sha",
                        "size": 23,
                        "url": "https://api.github.com/repos/acme/widgets/git/blobs/file-sha",
                    }
                ],
            },
        )
    return httpx.Response(404, json={"message": "Not Found", "documentation_url": "https://docs.github.com/rest"})


def github_file(filename: str) -> dict[str, object]:
    return {
        "sha": f"sha-{filename}",
        "filename": filename,
        "status": "modified",
        "additions": 1,
        "deletions": 0,
        "changes": 1,
        "blob_url": f"https://github.com/acme/widgets/blob/head-sha/{filename}",
        "raw_url": f"https://raw.githubusercontent.com/acme/widgets/head-sha/{filename}",
        "contents_url": f"https://api.github.com/repos/acme/widgets/contents/{filename}?ref=head-sha",
        "patch": "@@ -1 +1,2 @@\n value = 1\n+value += 1\n",
    }


def github_metadata() -> dict[str, object]:
    return {
        "number": 42,
        "base": {"sha": "base-sha", "ref": "main", "repo": {"full_name": "acme/widgets"}},
        "head": {"sha": "head-sha", "ref": "feature", "repo": {"full_name": "acme/widgets"}},
        "html_url": "https://github.com/acme/widgets/pull/42",
    }


def test_pr_url_snapshot_uses_read_only_metadata_and_file_patch_requests():
    """Ignoring PR metadata/files or patch parsing would lose this review input."""
    provider = GitHubProvider(
        Settings(github_token="secret-token"),
        transport=httpx.MockTransport(github_transport),
    )

    snapshot = provider.snapshot(
        "https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET
    )

    assert snapshot.repository == "acme/widgets"
    assert snapshot.base_ref == "base-sha"
    assert snapshot.head_ref == "head-sha"
    assert snapshot.files[0].path == "src/app.py"
    assert snapshot.files[0].hunks[0].added_lines == (2,)


def test_api_errors_do_not_expose_the_server_side_token():
    """Leaking request configuration while reporting API errors must be impossible."""
    provider = GitHubProvider(
        Settings(github_token="secret-token"),
        transport=httpx.MockTransport(lambda request: httpx.Response(401, json={"message": "Bad credentials"})),
    )

    with pytest.raises(GitHubProviderError) as error:
        provider.snapshot("https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET)

    assert "secret-token" not in str(error.value)


def test_github_snapshot_uses_head_tree_blob_sizes_for_the_one_megabyte_limit():
    """Ignoring the head tree would include the oversized standard PR file."""
    tree_requests: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json=github_metadata())
        if request.url.path.endswith("/pulls/42/files"):
            return httpx.Response(
                200, json=[github_file("src/normal.py"), github_file("src/too_large.py")]
            )
        tree_requests.append(request.url.params["recursive"])
        return httpx.Response(
            200,
            json={
                "sha": "head-sha",
                "url": "https://api.github.com/repos/acme/widgets/git/trees/head-sha",
                "truncated": False,
                "tree": [
                    {"path": "src/normal.py", "mode": "100644", "type": "blob", "sha": "normal", "size": 23, "url": "https://api.github.com/blob/normal"},
                    {"path": "src/too_large.py", "mode": "100644", "type": "blob", "sha": "large", "size": 1_000_001, "url": "https://api.github.com/blob/large"},
                ],
            },
        )

    provider = GitHubProvider(
        Settings(github_token="server-only-token"), transport=httpx.MockTransport(transport)
    )

    snapshot = provider.snapshot("https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET)

    assert tree_requests == ["1"]
    assert [file.path for file in snapshot.files] == ["src/normal.py"]
    assert snapshot.skipped_files == ("src/too_large.py",)


def test_github_snapshot_keeps_tree_mapped_files_when_tree_is_truncated():
    """Treating a truncated tree as complete would accept an unknown-size file."""
    def transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json=github_metadata())
        if request.url.path.endswith("/pulls/42/files"):
            return httpx.Response(200, json=[github_file("src/known.py"), github_file("src/missing.py")])
        return httpx.Response(
            200,
            json={
                "sha": "head-sha",
                "url": "https://api.github.com/repos/acme/widgets/git/trees/head-sha",
                "truncated": True,
                "tree": [
                    {"path": "src/known.py", "mode": "100644", "type": "blob", "sha": "known", "size": 21, "url": "https://api.github.com/blob/known"}
                ],
            },
        )

    provider = GitHubProvider(
        Settings(github_token="server-only-token"), transport=httpx.MockTransport(transport)
    )

    snapshot = provider.snapshot("https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET)

    assert [file.path for file in snapshot.files] == ["src/known.py"]
    assert snapshot.skipped_files == ("src/missing.py",)


def test_github_snapshot_does_not_use_base_size_for_modified_file_missing_from_truncated_head_tree():
    """A stale small base blob must not bypass the size guard for a modified head file."""
    tree_requests: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json=github_metadata())
        if request.url.path.endswith("/pulls/42/files"):
            return httpx.Response(200, json=[github_file("src/changed.py")])
        revision = request.url.path.rsplit("/", 1)[-1]
        tree_requests.append(revision)
        if revision == "head-sha":
            return httpx.Response(
                200,
                json={
                    "sha": "head-sha",
                    "url": "https://api.github.com/tree/head",
                    "truncated": True,
                    "tree": [],
                },
            )
        return httpx.Response(
            200,
            json={
                "sha": "base-sha",
                "url": "https://api.github.com/tree/base",
                "truncated": False,
                "tree": [
                    {
                        "path": "src/changed.py",
                        "mode": "100644",
                        "type": "blob",
                        "sha": "old-sha",
                        "size": 23,
                        "url": "https://api.github.com/blob/old-sha",
                    }
                ],
            },
        )

    provider = GitHubProvider(
        Settings(github_token="server-only-token"), transport=httpx.MockTransport(transport)
    )

    snapshot = provider.snapshot("https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET)

    assert tree_requests == ["head-sha"]
    assert snapshot.files == ()
    assert snapshot.skipped_files == ("src/changed.py",)


def test_github_snapshot_uses_base_tree_size_for_a_deleted_file():
    """Using only the head tree drops a deleted file that still has a review patch."""
    tree_requests: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json=github_metadata())
        if request.url.path.endswith("/pulls/42/files"):
            return httpx.Response(
                200,
                json=[
                    {
                        "sha": "deleted-sha",
                        "filename": "src/deleted.py",
                        "status": "removed",
                        "additions": 0,
                        "deletions": 2,
                        "changes": 2,
                        "blob_url": "https://github.com/acme/widgets/blob/base-sha/src/deleted.py",
                        "raw_url": "https://raw.githubusercontent.com/acme/widgets/base-sha/src/deleted.py",
                        "contents_url": "https://api.github.com/repos/acme/widgets/contents/src/deleted.py?ref=base-sha",
                        "patch": "@@ -1,2 +0,0 @@\n-deleted = True\n-old = True\n",
                    }
                ],
            )
        tree_requests.append(request.url.path.rsplit("/", 1)[-1])
        if request.url.path.endswith("/head-sha"):
            return httpx.Response(
                200,
                json={"sha": "head-sha", "url": "https://api.github.com/tree/head", "truncated": False, "tree": []},
            )
        return httpx.Response(
            200,
            json={
                "sha": "base-sha",
                "url": "https://api.github.com/tree/base",
                "truncated": False,
                "tree": [
                    {"path": "src/deleted.py", "mode": "100644", "type": "blob", "sha": "deleted-sha", "size": 77, "url": "https://api.github.com/blob/deleted-sha"}
                ],
            },
        )

    provider = GitHubProvider(
        Settings(github_token="server-only-token"), transport=httpx.MockTransport(transport)
    )

    snapshot = provider.snapshot("https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET)

    assert tree_requests == ["head-sha", "base-sha"]
    assert [file.path for file in snapshot.files] == ["src/deleted.py"]
    assert snapshot.files[0].size_bytes == 77
    assert "-deleted = True" in snapshot.files[0].patch


def test_github_snapshot_follows_files_pagination_before_applying_limits():
    """Stopping after page one would miss the reviewable file on page two."""
    requested_pages: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json=github_metadata())
        if request.url.path.endswith("/git/trees/head-sha"):
            return httpx.Response(
                200,
                json={
                    "sha": "head-sha",
                    "url": "https://api.github.com/repos/acme/widgets/git/trees/head-sha",
                    "truncated": False,
                    "tree": [
                        {"path": "src/page_two.py", "mode": "100644", "type": "blob", "sha": "page-two", "size": 23, "url": "https://api.github.com/blob/page-two"}
                    ],
                },
            )
        if request.url.path.endswith("/git/trees/base-sha"):
            return httpx.Response(
                200,
                json={
                    "sha": "base-sha",
                    "url": "https://api.github.com/repos/acme/widgets/git/trees/base-sha",
                    "truncated": False,
                    "tree": [],
                },
            )
        requested_pages.append(request.url.params["page"])
        if request.url.params["page"] == "1":
            return httpx.Response(200, json=[github_file(f"vendor/lib_{index}.py") for index in range(100)])
        return httpx.Response(200, json=[github_file("src/page_two.py")])

    provider = GitHubProvider(
        Settings(github_token="server-only-token"), transport=httpx.MockTransport(transport)
    )

    snapshot = provider.snapshot("https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET)

    assert requested_pages == ["1", "2"]
    assert [file.path for file in snapshot.files] == ["src/page_two.py"]

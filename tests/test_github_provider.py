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
                    "size": 23,
                    "blob_url": "https://github.com/acme/widgets/blob/head-sha/src/app.py",
                    "raw_url": "https://raw.githubusercontent.com/acme/widgets/head-sha/src/app.py",
                    "contents_url": "https://api.github.com/repos/acme/widgets/contents/src/app.py?ref=head-sha",
                    "patch": "@@ -1 +1,2 @@\n value = 1\n+value += 1\n",
                }
            ],
        )
    return httpx.Response(404, json={"message": "Not Found", "documentation_url": "https://docs.github.com/rest"})


def github_file(filename: str, *, size: int = 23) -> dict[str, object]:
    return {
        "sha": f"sha-{filename}",
        "filename": filename,
        "status": "modified",
        "additions": 1,
        "deletions": 0,
        "changes": 1,
        "size": size,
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


def test_github_snapshot_skips_a_file_larger_than_one_megabyte():
    """Ignoring the API's file size would exceed the per-file review limit."""
    def transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json=github_metadata())
        return httpx.Response(200, json=[github_file("src/too_large.py", size=1_000_001)])

    provider = GitHubProvider(
        Settings(github_token="server-only-token"), transport=httpx.MockTransport(transport)
    )

    snapshot = provider.snapshot("https://github.com/acme/widgets/pull/42", mode=ReviewMode.CHANGESET)

    assert snapshot.files == ()
    assert snapshot.skipped_files == ("src/too_large.py",)


def test_github_snapshot_follows_files_pagination_before_applying_limits():
    """Stopping after page one would miss the reviewable file on page two."""
    requested_pages: list[str] = []

    def transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pulls/42"):
            return httpx.Response(200, json=github_metadata())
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

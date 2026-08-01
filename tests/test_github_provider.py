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
    return httpx.Response(404, json={"message": "Not Found", "documentation_url": "https://docs.github.com/rest"})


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

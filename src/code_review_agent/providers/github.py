"""Read-only GitHub pull-request source provider."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import re

import httpx

from ..diff_parser import parse_unified_diff
from ..domain import GitHubPullRequestSource, RepositoryFile, RepositorySnapshot, ReviewMode
from ..settings import Settings
from .local_git import MAX_DIFF_LINES, MAX_FILE_BYTES, MAX_FILES, _should_skip_path


_PR_URL = re.compile(
    r"^https://github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repository>[A-Za-z0-9_.-]+)/pull/(?P<number>[1-9]\d*)/?(?:[?#].*)?$"
)


class GitHubProviderError(ValueError):
    """A safe, token-free GitHub API error."""


@dataclass(frozen=True, slots=True)
class _GitTree:
    blob_sizes: dict[str, int]
    truncated: bool
    paths: tuple[str, ...]


class GitHubProvider:
    """Fetches PR metadata and patches from the GitHub REST API using GET only."""

    def __init__(self, settings: Settings, *, transport: httpx.BaseTransport | None = None) -> None:
        if not settings.github_token:
            raise GitHubProviderError("GitHub token is not configured")
        self._client = httpx.Client(
            base_url="https://api.github.com",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {settings.github_token}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            transport=transport,
            timeout=20.0,
        )

    def snapshot(self, pr_url: str, *, mode: ReviewMode) -> RepositorySnapshot:
        if mode is ReviewMode.MAINTENANCE:
            raise GitHubProviderError("GitHub PR sources support changeset or combined mode only")
        source = self._parse_pr_url(pr_url)
        prefix = f"/repos/{source.owner}/{source.repository}/pulls/{source.number}"
        metadata = self._get_json(prefix)
        base = _nested_string(metadata, "base", "sha")
        head = _nested_string(metadata, "head", "sha")
        head_tree = self._tree_blob_sizes(source.owner, source.repository, head)
        raw_files = self._get_paginated_files(f"{prefix}/files")
        base_tree = None
        if any(
            file.get("status") == "removed"
            and isinstance(file.get("filename"), str)
            and file["filename"] not in head_tree.blob_sizes
            for file in raw_files
        ):
            base_tree = self._tree_blob_sizes(source.owner, source.repository, base)
        files, skipped = self._limited_files(raw_files, head_tree, base_tree)
        return RepositorySnapshot(
            source=source,
            mode=mode,
            files=files,
            repository=f"{source.owner}/{source.repository}",
            base_ref=base,
            head_ref=head,
            skipped_files=tuple(skipped),
            available_paths=head_tree.paths,
            available_paths_complete=not head_tree.truncated,
        )

    def _parse_pr_url(self, value: str) -> GitHubPullRequestSource:
        match = _PR_URL.fullmatch(value)
        if not match:
            raise GitHubProviderError("source must be a standard GitHub pull-request URL")
        return GitHubPullRequestSource(
            owner=match["owner"],
            repository=match["repository"],
            number=int(match["number"]),
            url=value,
        )

    def _get_json(self, path: str, *, params: dict[str, int] | None = None) -> dict | list:
        try:
            response = self._client.get(path, params=params)
        except httpx.HTTPError as error:
            raise GitHubProviderError("GitHub request failed") from error
        if response.is_error:
            message = "GitHub API request failed"
            try:
                body = response.json()
                if isinstance(body, dict) and isinstance(body.get("message"), str):
                    message = f"GitHub API request failed: {body['message']}"
            except ValueError:
                pass
            raise GitHubProviderError(message)
        try:
            return response.json()
        except ValueError as error:
            raise GitHubProviderError("GitHub API returned invalid JSON") from error

    def _get_paginated_files(self, path: str) -> list[dict]:
        all_files: list[dict] = []
        page = 1
        while True:
            payload = self._get_json(path, params={"per_page": 100, "page": page})
            if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
                raise GitHubProviderError("GitHub API returned an invalid files response")
            all_files.extend(payload)
            if len(payload) < 100:
                return all_files
            page += 1

    def _tree_blob_sizes(self, owner: str, repository: str, revision: str) -> _GitTree:
        payload = self._get_json(
            f"/repos/{owner}/{repository}/git/trees/{revision}", params={"recursive": 1}
        )
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("tree"), list)
            or not isinstance(payload.get("truncated"), bool)
        ):
            raise GitHubProviderError("GitHub API returned an invalid tree response")
        sizes: dict[str, int] = {}
        for entry in payload["tree"]:
            if not isinstance(entry, dict) or entry.get("type") != "blob":
                continue
            path = entry.get("path")
            size = entry.get("size")
            if isinstance(path, str) and isinstance(size, int) and not isinstance(size, bool) and size >= 0:
                sizes[path] = size
        return _GitTree(blob_sizes=sizes, truncated=payload["truncated"], paths=tuple(sizes))

    def _limited_files(
        self, raw_files: list[dict], head_tree: _GitTree, base_tree: _GitTree | None
    ) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        files: list[RepositoryFile] = []
        skipped: list[str] = []
        diff_lines = 0
        for raw in raw_files:
            path = raw.get("filename")
            patch = raw.get("patch")
            size = self._pr_file_size(raw, head_tree, base_tree)
            if (
                not isinstance(path, str)
                or not isinstance(patch, str)
                or not isinstance(size, int)
                or isinstance(size, bool)
                or size > MAX_FILE_BYTES
                or _should_skip_path(path)
            ):
                if isinstance(path, str):
                    skipped.append(path)
                continue
            parsed = parse_unified_diff(patch, fallback_path=path)[0]
            patch_lines = patch.count("\n")
            if len(files) >= MAX_FILES or diff_lines + patch_lines > MAX_DIFF_LINES:
                skipped.append(path)
                continue
            files.append(
                RepositoryFile(
                    path=parsed.path,
                    patch=parsed.patch,
                    hunks=parsed.hunks,
                    size_bytes=size,
                    is_binary=parsed.is_binary,
                )
            )
            diff_lines += patch_lines
        return tuple(files), skipped

    @staticmethod
    def _pr_file_size(raw: dict, head_tree: _GitTree, base_tree: _GitTree | None) -> int | None:
        path = raw.get("filename")
        if not isinstance(path, str):
            return None
        size = head_tree.blob_sizes.get(path)
        if size is not None:
            return size
        if raw.get("status") == "removed" and base_tree is not None:
            return base_tree.blob_sizes.get(path)
        if head_tree.truncated:
            # The head blob may have been omitted, so an old base size is not evidence
            # that the current file is within the limit.
            return None
        return None


def _nested_string(payload: dict | list, parent: str, child: str) -> str:
    if not isinstance(payload, dict) or not isinstance(payload.get(parent), dict):
        raise GitHubProviderError("GitHub API returned incomplete pull-request metadata")
    value = payload[parent].get(child)
    if not isinstance(value, str):
        raise GitHubProviderError("GitHub API returned incomplete pull-request metadata")
    return value

"""Optional OpenAI-compatible structured reviewer; deterministic rules remain authoritative."""

from __future__ import annotations

import json
from typing import Any

import httpx

from .analyzers import _RULES
from .domain import Evidence, Finding, RepositoryFile


class OpenAICompatibleSupplement:
    """Best-effort structured supplement that cannot publish, execute, or bypass verification."""

    def __init__(self, *, base_url: str, api_key: str, model: str) -> None:
        self._base_url, self._api_key, self._model = base_url.rstrip("/"), api_key, model

    def review(self, files: tuple[RepositoryFile, ...]) -> tuple[Finding, ...]:
        payload = {"model": self._model, "response_format": {"type": "json_object"}, "messages": [{"role": "system", "content": "Return only JSON findings using known rule_id values and exact supplied evidence."}, {"role": "user", "content": json.dumps([{"path": file.path, "content": file.content or file.patch} for file in files])}]}
        try:
            response = httpx.post(f"{self._base_url}/chat/completions", headers={"Authorization": f"Bearer {self._api_key}"}, json=payload, timeout=15.0)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            return self._parse(json.loads(content), files)
        except (httpx.HTTPError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            return ()

    @staticmethod
    def _parse(payload: Any, files: tuple[RepositoryFile, ...]) -> tuple[Finding, ...]:
        sources = {file.path: (file.content or "").splitlines() for file in files}
        findings: list[Finding] = []
        for item in payload.get("findings", []) if isinstance(payload, dict) else []:
            if not isinstance(item, dict) or item.get("rule_id") not in _RULES:
                continue
            path, line = item.get("path"), item.get("line")
            if not isinstance(path, str) or not isinstance(line, int) or line < 1 or line > len(sources.get(path, ())):
                continue
            rule = _RULES[item["rule_id"]]
            excerpt = sources[path][line - 1]
            findings.append(Finding(title=rule.title, message=f"{rule.title}: {excerpt.strip()}", severity=rule.severity, evidence=(Evidence(path, line, line, excerpt.strip()),), category=rule.category, confidence=rule.confidence, impact=rule.impact, recommendation=rule.recommendation, detector="openai_compatible_supplement", rule_id=rule.rule_id, changed_line=True))
        return tuple(findings)

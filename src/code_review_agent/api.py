"""FastAPI surface for the copy-only review service."""

from __future__ import annotations

import json
from queue import Queue
from threading import Thread
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .domain import ReviewFocus, ReviewMode
from .evaluation import run_evaluation
from .service import ReviewService
from .settings import Settings


class _LocalSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["local"]
    path: str


class _GitHubSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["github"]
    url: str


class _ReviewPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Annotated[_LocalSource | _GitHubSource, Field(discriminator="kind")]
    mode: ReviewMode = ReviewMode.CHANGESET
    focus_categories: tuple[ReviewFocus, ...] = tuple(ReviewFocus)
    base_ref: str | None = None
    head_ref: str | None = None
    uncommitted: bool | None = None

    @model_validator(mode="after")
    def validate_source_contract(self):
        if self.source.kind == "github":
            if self.mode is not ReviewMode.CHANGESET:
                raise ValueError("GitHub sources support changeset mode only")
            if self.base_ref or self.head_ref or self.uncommitted is not None:
                raise ValueError("GitHub sources do not accept local Git options")
            return self
        working_tree = True if self.uncommitted is None else self.uncommitted
        if working_tree and (self.base_ref or self.head_ref):
            raise ValueError("working-tree reviews do not accept base/head refs")
        if not working_tree and not (self.base_ref and self.head_ref):
            raise ValueError("historical reviews require both base/head refs")
        return self


class _LocalValidationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str


def create_app(service: ReviewService | None = None) -> FastAPI:
    application = FastAPI(title="Code Review Agent", version="0.1.0")
    settings = Settings.from_environment()
    review_service = service or ReviewService(settings, runtime_root=settings.runtime_root)

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "instance_id": settings.instance_id}

    @application.post("/reviews")
    def reviews(payload: _ReviewPayload) -> dict:
        return review_service.create_review(
            payload.source.model_dump(), mode=payload.mode, base_ref=payload.base_ref,
            head_ref=payload.head_ref,
            uncommitted=(
                True
                if payload.source.kind == "local" and payload.uncommitted is None
                else payload.uncommitted
            ),
            focus_categories=payload.focus_categories,
        )

    @application.post("/reviews/stream")
    def review_stream(payload: _ReviewPayload) -> StreamingResponse:
        def event_source():
            for name, event in review_service.stream_review(
                payload.source.model_dump(), mode=payload.mode, base_ref=payload.base_ref,
                head_ref=payload.head_ref,
                uncommitted=(
                    True
                    if payload.source.kind == "local" and payload.uncommitted is None
                    else payload.uncommitted
                ),
                focus_categories=payload.focus_categories,
            ):
                yield f"event: {name}\ndata: {json.dumps(event, separators=(',', ':'))}\n\n"
                if name == "result":
                    return

        return StreamingResponse(event_source(), media_type="text/event-stream")

    @application.get("/reviews/{review_id}")
    def review(review_id: int) -> dict:
        try:
            return review_service.get_review(review_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="review not found") from error

    @application.get("/reviews/{review_id}/draft-comments")
    def draft_comments(review_id: int) -> list[dict]:
        try:
            return review_service.draft_comments(review_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="review not found") from error

    @application.get("/reviews/{review_id}/trace")
    def trace(review_id: int) -> dict[str, list[dict]]:
        try:
            return {"events": review_service.trace(review_id)}
        except KeyError as error:
            raise HTTPException(status_code=404, detail="review not found") from error

    @application.post("/repositories/local/validate")
    def validate_local(payload: _LocalValidationPayload) -> dict:
        try:
            return review_service.validate_local(payload.path)
        except ValueError as error:
            raise HTTPException(status_code=422, detail="invalid local repository") from error

    @application.post("/evaluations")
    def evaluation() -> dict:
        return run_evaluation(output_path=review_service.runtime_root / "evaluation.json")

    return application


app = create_app()

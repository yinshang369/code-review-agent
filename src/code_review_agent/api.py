"""FastAPI surface for the copy-only review service."""

from __future__ import annotations

import json
from queue import Queue
from threading import Thread
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from .domain import ReviewMode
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
    base_ref: str | None = None
    head_ref: str | None = None
    uncommitted: bool = True


class _LocalValidationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str


def create_app(service: ReviewService | None = None) -> FastAPI:
    application = FastAPI(title="Code Review Agent", version="0.1.0")
    review_service = service or ReviewService(Settings.from_environment())

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.post("/reviews")
    def reviews(payload: _ReviewPayload) -> dict:
        return review_service.create_review(
            payload.source.model_dump(), mode=payload.mode, base_ref=payload.base_ref,
            head_ref=payload.head_ref, uncommitted=payload.uncommitted,
        )

    @application.post("/reviews/stream")
    def review_stream(payload: _ReviewPayload) -> StreamingResponse:
        def event_source():
            queue: Queue[tuple[str, dict]] = Queue()
            def work() -> None:
                result = review_service.create_review(
                    payload.source.model_dump(), mode=payload.mode, base_ref=payload.base_ref,
                    head_ref=payload.head_ref, uncommitted=payload.uncommitted,
                    on_event=lambda event: queue.put(("progress", event)),
                )
                queue.put(("result", result))
            Thread(target=work, daemon=True).start()
            while True:
                name, event = queue.get()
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

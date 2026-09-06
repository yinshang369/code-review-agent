"""Command-line entry point for copy-only local/GitHub review and evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .domain import ReviewMode
from .evaluation import run_evaluation
from .service import ReviewService
from .settings import Settings


def main() -> int:
    parser = argparse.ArgumentParser(prog="code-review-agent")
    commands = parser.add_subparsers(dest="command", required=True)
    review = commands.add_parser("review")
    sources = review.add_subparsers(dest="source", required=True)
    local = sources.add_parser("local")
    local.add_argument("path")
    local.add_argument("--base")
    local.add_argument("--head")
    local.add_argument("--uncommitted", action=argparse.BooleanOptionalAction, default=True)
    github = sources.add_parser("github")
    github.add_argument("url")
    local.add_argument("--mode", choices=[choice.value for choice in ReviewMode], default=ReviewMode.CHANGESET.value)
    github.add_argument("--mode", choices=[ReviewMode.CHANGESET.value], default=ReviewMode.CHANGESET.value)
    evaluate = commands.add_parser("evaluation")
    evaluate.add_argument("--output", default="eval_results/evaluation.json")
    args = parser.parse_args()
    if args.command == "evaluation":
        print(json.dumps(run_evaluation(output_path=Path(args.output)), indent=2))
        return 0
    if args.source == "local":
        if args.uncommitted and (args.base or args.head):
            parser.error("working-tree reviews do not accept --base/--head")
        if not args.uncommitted and not (args.base and args.head):
            parser.error("historical reviews require both --base and --head")
    settings = Settings.from_environment()
    service = ReviewService(settings, runtime_root=settings.runtime_root)
    source = {"kind": args.source, "path": args.path} if args.source == "local" else {"kind": "github", "url": args.url}
    result = service.create_review(
        source, mode=args.mode, base_ref=getattr(args, "base", None),
        head_ref=getattr(args, "head", None),
        uncommitted=args.uncommitted if args.source == "local" else None,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

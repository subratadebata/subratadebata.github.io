from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from techbrief.card import render_branded_card
from techbrief.collector import collect_with_report
from techbrief.core import Article, article_to_dict
from techbrief.generator import generate_post
from techbrief.github_issues import (
    GitHubIssueError,
    GitHubIssueOutcomeUnknown,
    create_review_issue,
)
from techbrief.process import score_articles
from techbrief.storage import JsonStore

ROOT = Path(__file__).resolve().parents[2]
LOGGER = logging.getLogger("techbrief")


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def load_local_environment(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            entry = line.strip()
            if not entry or entry.startswith("#"):
                continue
            key, separator, value = entry.partition("=")
            key = key.strip()
            if not separator or not key:
                raise ValueError(f"Invalid local environment entry on line {line_number}.")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            os.environ.setdefault(key, value)


def write_action_output(name: str, value: str) -> None:
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as stream:
            stream.write(f"{name}={value}\n")


def write_summary(text: str) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as stream:
            stream.write(text + "\n")


def refresh_pending_drafts(
    drafts: dict[str, dict[str, Any]],
    history: list[dict[str, Any]],
    articles: list[Article],
) -> bool:
    articles_by_id = {article.article_id: article for article in articles}
    changed = False
    for article_id, draft in drafts.items():
        article = articles_by_id.get(article_id)
        if not article or draft.get("status") not in {"review_pending", "ready"}:
            continue
        refreshed = {
            **draft,
            **article_to_dict(article),
            "content": generate_post(article),
            "status": draft["status"],
        }
        drafts[article_id] = refreshed
        for record in history:
            if record.get("article_id") == article_id and record.get("status") in {
                "review_pending",
                "ready",
            }:
                record.update(refreshed)
        changed = True
    return changed


def prepare(store: JsonStore, settings: dict[str, Any], selected_draft_id: str | None) -> str:
    feeds = load_json(ROOT / "config" / "feeds.json")
    categories = load_json(ROOT / "config" / "categories.json")
    all_articles, feed_reports = collect_with_report(
        feeds,
        int(settings["request_timeout_seconds"]),
        settings["user_agent"],
        int(settings["max_article_age_days"]),
    )
    scored_articles = score_articles(
        all_articles,
        categories,
    )
    history = store.history()
    drafts = store.drafts()
    if refresh_pending_drafts(drafts, history, scored_articles):
        store.save_drafts(drafts)
        store.save_history(history)
    seen_ids = {item["article_id"] for item in history}
    minimum_score = float(settings["minimum_score"])
    diagnostics = []
    for article in scored_articles:
        if article.category == "uncategorized":
            reason = "no_category_match"
        elif article.score < minimum_score:
            reason = "below_minimum_score"
        elif article.article_id in seen_ids:
            reason = "already_in_history"
        else:
            reason = "eligible"
        diagnostics.append(
            {
                "article_id": article.article_id,
                "title": article.title,
                "url": article.url,
                "source": article.source,
                "published_at": article.published_at,
                "category": article.category,
                "score": article.score,
                "eligible": reason == "eligible",
                "reason": reason,
            }
        )
        LOGGER.info(
            "Article score %.2f (%s): %s — %s",
            article.score,
            reason,
            article.title,
            article.url,
        )
    existing = drafts.get(selected_draft_id) if selected_draft_id else None
    if selected_draft_id and not existing:
        raise ValueError(f"No saved draft exists for ID {selected_draft_id}.")

    if existing:
        selected = existing
    else:
        candidates = [
            article
            for article in scored_articles
            if article.category != "uncategorized"
            and article.score >= minimum_score
            and article.article_id not in seen_ids
        ][: int(settings["max_articles_per_run"])]
        if not candidates:
            pending_drafts = [
                draft
                for draft in drafts.values()
                if draft.get("status") == "review_pending"
                and draft.get("category") != "uncategorized"
                and float(draft.get("score", 0)) >= minimum_score
            ]
            if pending_drafts:
                selected = max(
                    pending_drafts,
                    key=lambda draft: (draft["score"], draft["published_at"]),
                )
                LOGGER.info(
                    "No new eligible story; keeping existing review draft %s available.",
                    selected["article_id"],
                )
            else:
                LOGGER.info(
                    "No fresh eligible stories. %d fresh articles were scored; minimum score is %.2f.",
                    len(scored_articles),
                    minimum_score,
                )
                write_action_output("article_id", "")
                summary = [
                    "## Tech Brief",
                    f"No draft created. {len(all_articles)} fresh articles collected; "
                    f"{sum(1 for item in diagnostics if item['eligible'])} eligible after ranking.",
                ]
                summary.extend(
                    f"- Score `{item['score']}` ({item['reason']}): "
                    f"[{item['title']}]({item['url']})"
                    for item in diagnostics[:10]
                )
                failed_feeds = [feed for feed in feed_reports if feed["status"] == "error"]
                summary.extend(
                    f"- Feed unavailable: {feed['name']} — {feed['error']}"
                    for feed in failed_feeds
                )
                write_summary("\n".join(summary))
                store.record_execution(
                    {
                        "status": "no_articles",
                        "collected": len(all_articles),
                        "scored": len(diagnostics),
                        "minimum_score": minimum_score,
                        "articles": diagnostics,
                        "feeds": feed_reports,
                    }
                )
                return ""
        else:
            article = candidates[0]
            selected = {
                **article_to_dict(article),
                "content": generate_post(article),
                "status": "review_pending",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            drafts[article.article_id] = selected
            store.save_drafts(drafts)
            history.append(
                {
                    **selected,
                    "github_issue_status": "pending",
                    "execution_timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            store.save_history(history)

    article_id = selected["article_id"]
    write_action_output("article_id", article_id)
    LOGGER.info("Prepared %s story: %s (%s)", selected["category"], selected["title"], article_id)
    write_summary(
        "## Tech Brief\n"
        f"- Candidate: [{selected['title']}]({selected['url']})\n"
        f"- Category: `{selected['category']}`; score: `{selected['score']}`\n"
        f"- Article ID: `{article_id}`\n"
        f"- Delivery: `GitHub issue for review`; state: `{selected['status']}`"
    )
    store.record_execution(
        {
            "status": "prepared",
            "article_id": article_id,
            "collected": len(all_articles),
            "scored": len(diagnostics),
            "minimum_score": minimum_score,
            "articles": diagnostics,
            "feeds": feed_reports,
        }
    )
    return article_id


def _article_from_draft(draft: dict[str, Any]) -> Article:
    return Article(
        title=draft["title"],
        description=draft["description"],
        source=draft["source"],
        url=draft["url"],
        published_at=draft["published_at"],
        category=draft["category"],
        credibility=int(draft["credibility"]),
        primary=bool(draft["primary"]),
        score=float(draft["score"]),
    )


def reserve_issue(store: JsonStore, article_id: str | None) -> str:
    if not article_id:
        write_action_output("issue_id", "")
        LOGGER.info("No draft selected for issue creation.")
        return ""
    history = store.history()
    drafts = store.drafts()
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", article_id)
        or article_id not in drafts
    ):
        raise ValueError(f"No saved draft exists for issue ID {article_id}.")
    record = next((item for item in history if item["article_id"] == article_id), None)
    if record and record["status"] in {"issue_creating", "issue_created", "issue_unknown"}:
        raise ValueError(
            f"Draft {article_id} is already {record['status']}; refusing a duplicate issue."
        )
    if drafts[article_id].get("status") != "review_pending":
        raise ValueError(
            f"Draft {article_id} is {drafts[article_id].get('status')}; "
            "only review_pending drafts can be sent for review."
        )
    try:
        preview_png = render_branded_card(_article_from_draft(drafts[article_id]))
        preview_path = ROOT / "data" / "previews" / f"{article_id}.png"
        preview_path.parent.mkdir(parents=True, exist_ok=True)
        preview_path.write_bytes(preview_png)
    except (OSError, ValueError) as exc:
        raise ValueError("Could not generate and save the draft preview image.") from exc

    drafts[article_id]["status_before_issue"] = "review_pending"
    drafts[article_id]["status"] = "issue_creating"
    if record:
        record["status_before_issue"] = "review_pending"
        record["status"] = "issue_creating"
        record["execution_timestamp"] = datetime.now(timezone.utc).isoformat()
    else:
        record = {**drafts[article_id], "github_issue_status": "pending"}
        history.append(record)
    store.save_drafts(drafts)
    store.save_history(history)
    write_action_output("issue_id", article_id)
    LOGGER.info("Reserved draft %s for one GitHub review issue.", article_id)
    return article_id


def create_reserved_issue(store: JsonStore, article_id: str) -> None:
    history = store.history()
    record = next((item for item in history if item["article_id"] == article_id), None)
    drafts = store.drafts()
    if not record or record["status"] != "issue_creating" or article_id not in drafts:
        raise ValueError(f"Draft {article_id} has no durable issue reservation.")
    try:
        repository = os.environ.get("GITHUB_REPOSITORY", "")
        branch = os.environ.get("GITHUB_REF_NAME", "")
        token = os.environ.get("GITHUB_TOKEN", "")
        owner, separator, repo_name = repository.partition("/")
        if not separator or not owner or not repo_name or not branch:
            raise GitHubIssueError(
                "GitHub repository and branch environment values are required."
            )
        preview_path = ROOT / "data" / "previews" / f"{article_id}.png"
        if not preview_path.is_file():
            raise GitHubIssueError("The reserved preview image is missing.")
        preview_url = (
            f"https://raw.githubusercontent.com/{owner}/{repo_name}/"
            f"{urllib.parse.quote(branch, safe='')}/tech-brief-automation/"
            f"data/previews/{article_id}.png"
        )
        issue = create_review_issue(
            repository,
            token,
            drafts[article_id],
            preview_url,
        )
    except GitHubIssueOutcomeUnknown as exc:
        record.pop("status_before_issue", None)
        drafts[article_id].pop("status_before_issue", None)
        record["status"] = "issue_unknown"
        record["github_issue_error"] = str(exc)
        drafts[article_id]["status"] = "issue_unknown"
        store.save_history(history)
        store.save_drafts(drafts)
        store.record_execution(
            {"status": "issue_unknown", "article_id": article_id, "error": str(exc)}
        )
        raise
    except GitHubIssueError as exc:
        previous_status = record.pop("status_before_issue", None)
        if previous_status is None:
            previous_status = drafts[article_id].pop("status_before_issue", "review_pending")
        else:
            drafts[article_id].pop("status_before_issue", None)
        record["status"] = previous_status
        record["github_issue_status"] = "failed"
        record["last_issue_error"] = str(exc)
        drafts[article_id]["status"] = previous_status
        drafts[article_id].pop("status_before_issue", None)
        drafts[article_id]["github_issue_status"] = "failed"
        drafts[article_id]["last_issue_error"] = str(exc)
        store.save_history(history)
        store.save_drafts(drafts)
        store.record_execution(
            {"status": "issue_failed", "article_id": article_id, "error": str(exc)}
        )
        raise
    record.pop("status_before_issue", None)
    record.pop("last_issue_error", None)
    record["status"] = "issue_created"
    record["github_issue_status"] = "created"
    record["github_issue_number"] = issue["number"]
    record["github_issue_url"] = issue["html_url"]
    record["issue_created_at"] = datetime.now(timezone.utc).isoformat()
    drafts[article_id].pop("status_before_issue", None)
    drafts[article_id].pop("last_issue_error", None)
    drafts[article_id]["status"] = "issue_created"
    drafts[article_id]["github_issue_status"] = "created"
    drafts[article_id]["github_issue_number"] = issue["number"]
    drafts[article_id]["github_issue_url"] = issue["html_url"]
    drafts[article_id]["issue_created_at"] = record["issue_created_at"]
    store.save_history(history)
    store.save_drafts(drafts)
    store.record_execution(
        {"status": "issue_created", "article_id": article_id, "issue_url": issue["html_url"]}
    )
    write_summary(f"- Draft review issue created: {issue['html_url']}")
    LOGGER.info("Created GitHub draft issue for %s: %s", article_id, issue["html_url"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Collect Tech Brief stories and create GitHub review issues."
    )
    parser.add_argument("command", choices=("prepare", "reserve-issue", "create-issue"))
    parser.add_argument("--article-id", help="Optional draft ID to prepare or send for review.")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    try:
        load_local_environment()
    except (OSError, ValueError) as exc:
        LOGGER.error("Could not load local environment: %s", exc)
        return 1
    settings = load_json(ROOT / "config" / "settings.json")
    store = JsonStore(ROOT / "data")
    try:
        if args.command == "prepare":
            prepare(store, settings, args.article_id)
        elif args.command == "reserve-issue":
            reserve_issue(store, args.article_id)
        else:
            if not args.article_id:
                parser.error("create-issue requires --article-id.")
            create_reserved_issue(store, args.article_id)
    except (GitHubIssueError, ValueError, OSError, json.JSONDecodeError) as exc:
        LOGGER.error("%s", exc)
        store.record_execution({"status": "failed", "error": str(exc)})
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

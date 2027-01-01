from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from techbrief.core import Article
from techbrief.github_issues import GitHubIssueError, GitHubIssueOutcomeUnknown
from techbrief.main import (
    load_local_environment,
    prepare,
    refresh_pending_drafts,
    reserve_issue,
    create_reserved_issue,
)
from techbrief.storage import JsonStore


class MainTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.store = JsonStore(Path(self.temp_dir.name))
        self.draft = {
            "article_id": "story-1",
            "title": "A company announces a new chip",
            "description": "A source-based summary of the chip announcement.",
            "source": "Example News",
            "url": "https://example.com/story",
            "credibility": 5,
            "primary": True,
            "category": "semiconductors",
            "score": 8,
            "published_at": "2026-01-01T00:00:00+00:00",
            "content": "Source: https://example.com/story",
            "status": "review_pending",
        }
        self.store.save_drafts({"story-1": self.draft.copy()})
        self.store.save_history(
            [{**self.draft, "status": "review_pending", "github_issue_status": "pending"}]
        )

    def test_issue_reservation_cannot_be_retried(self):
        with (
            patch("techbrief.main.ROOT", Path(self.temp_dir.name)),
            patch("techbrief.main.render_branded_card", return_value=b"png-data"),
        ):
            self.assertEqual(reserve_issue(self.store, "story-1"), "story-1")
            self.assertEqual(self.store.history()[0]["status"], "issue_creating")
            with self.assertRaisesRegex(ValueError, "already issue_creating"):
                reserve_issue(self.store, "story-1")

    def test_issue_creation_assigns_and_persists_the_public_review_issue(self):
        with (
            patch("techbrief.main.ROOT", Path(self.temp_dir.name)),
            patch("techbrief.main.render_branded_card", return_value=b"png-data"),
            patch(
                "techbrief.main.create_review_issue",
                return_value={
                    "number": 42,
                    "html_url": "https://github.com/owner/repo/issues/42",
                },
            ) as create_issue,
            patch.dict(
                os.environ,
                {
                    "GITHUB_REPOSITORY": "owner/repo",
                    "GITHUB_REF_NAME": "main",
                    "GITHUB_TOKEN": "test-token",
                },
                clear=False,
            ),
        ):
            reserve_issue(self.store, "story-1")
            create_reserved_issue(self.store, "story-1")

        issue_call = create_issue.call_args.args
        self.assertEqual(issue_call[0], "owner/repo")
        self.assertEqual(issue_call[1], "test-token")
        self.assertEqual(issue_call[2]["content"], self.draft["content"])
        self.assertIn("main/tech-brief-automation/data/previews/story-1.png", issue_call[3])
        self.assertTrue(
            (Path(self.temp_dir.name) / "data" / "previews" / "story-1.png").is_file()
        )
        self.assertEqual(self.store.drafts()["story-1"]["status"], "issue_created")
        self.assertEqual(
            self.store.drafts()["story-1"]["github_issue_url"],
            "https://github.com/owner/repo/issues/42",
        )

    def test_known_github_error_restores_draft_for_a_future_attempt(self):
        with (
            patch("techbrief.main.ROOT", Path(self.temp_dir.name)),
            patch("techbrief.main.render_branded_card", return_value=b"png-data"),
            patch.dict(
                os.environ,
                {
                    "GITHUB_REPOSITORY": "owner/repo",
                    "GITHUB_REF_NAME": "main",
                    "GITHUB_TOKEN": "test-token",
                },
                clear=False,
            ),
        ):
            reserve_issue(self.store, "story-1")
            with patch(
                "techbrief.main.create_review_issue",
                side_effect=GitHubIssueError("Issues permission denied"),
            ):
                with self.assertRaisesRegex(GitHubIssueError, "permission denied"):
                    create_reserved_issue(self.store, "story-1")

        self.assertEqual(self.store.drafts()["story-1"]["status"], "review_pending")

    def test_unknown_github_issue_result_is_not_retried(self):
        with (
            patch("techbrief.main.ROOT", Path(self.temp_dir.name)),
            patch("techbrief.main.render_branded_card", return_value=b"png-data"),
            patch.dict(
                os.environ,
                {
                    "GITHUB_REPOSITORY": "owner/repo",
                    "GITHUB_REF_NAME": "main",
                    "GITHUB_TOKEN": "test-token",
                },
                clear=False,
            ),
        ):
            reserve_issue(self.store, "story-1")
            with patch(
                "techbrief.main.create_review_issue",
                side_effect=GitHubIssueOutcomeUnknown("outcome unknown"),
            ):
                with self.assertRaisesRegex(GitHubIssueOutcomeUnknown, "outcome unknown"):
                    create_reserved_issue(self.store, "story-1")

        self.assertEqual(self.store.drafts()["story-1"]["status"], "issue_unknown")
        with self.assertRaisesRegex(ValueError, "already issue_unknown"):
            reserve_issue(self.store, "story-1")

    def test_refresh_updates_an_existing_review_draft_from_current_scoring(self):
        old_draft = {
            **self.draft,
            "category": "semiconductors",
            "content": "Old inaccurate draft",
        }
        history = [{**old_draft, "github_issue_status": "pending"}]
        article = Article(
            "Fusion reactor progress",
            "A tokamak fusion demonstration is planned.",
            "IEEE Spectrum",
            "https://example.com/fusion",
            "2026-01-01T00:00:00+00:00",
            "emerging_technology",
            4,
            False,
            6.0,
        )
        old_draft["article_id"] = article.article_id
        history[0]["article_id"] = article.article_id
        drafts = {article.article_id: old_draft.copy()}

        self.assertTrue(refresh_pending_drafts(drafts, history, [article]))
        self.assertEqual(drafts[article.article_id]["category"], "emerging_technology")
        self.assertIn("broader significance", drafts[article.article_id]["content"])
        self.assertEqual(history[0]["category"], "emerging_technology")

    def test_local_environment_file_loads_values_without_overriding_existing_env(self):
        env_path = Path(self.temp_dir.name) / ".env"
        env_path.write_text(
            "# Local application settings\n"
            "TECH_BRIEF_LOCAL_TEST='local-test-value'\n",
            encoding="utf-8",
        )
        with patch.dict("os.environ", {"TECH_BRIEF_LOCAL_TEST": "existing-value"}, clear=False):
            load_local_environment(env_path)
            self.assertEqual(os.environ["TECH_BRIEF_LOCAL_TEST"], "existing-value")

    def test_invalid_local_environment_line_fails_explicitly(self):
        env_path = Path(self.temp_dir.name) / ".env"
        env_path.write_text("NOT_A_VALID_ENTRY\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "line 1"):
            load_local_environment(env_path)

    def test_prepare_refreshes_and_returns_an_existing_eligible_draft(self):
        article = Article(
            "AI model update",
            "A new AI model is now available to researchers.",
            "Google AI Blog",
            "https://example.com/ai-model",
            datetime.now(timezone.utc).isoformat(),
            "",
            5,
            True,
        )
        old_draft = {
            **self.draft,
            "article_id": article.article_id,
            "title": article.title,
            "url": article.url,
            "category": "uncategorized",
            "score": 0,
            "status": "review_pending",
            "content": "Old draft",
            "published_at": article.published_at,
        }
        self.store.save_drafts({article.article_id: old_draft})
        self.store.save_history(
            [{**old_draft, "github_issue_status": "pending", "status": "review_pending"}]
        )
        settings = {
            "request_timeout_seconds": 1,
            "user_agent": "test",
            "max_article_age_days": 3,
            "minimum_score": 4.5,
            "max_articles_per_run": 20,
        }

        with patch(
            "techbrief.main.collect_with_report",
            return_value=([article], []),
        ):
            selected_id = prepare(self.store, settings, None)

        self.assertEqual(selected_id, article.article_id)
        self.assertIn(article.description, self.store.drafts()[article.article_id]["content"])
        self.assertEqual(self.store.history()[0]["category"], "artificial_intelligence")


if __name__ == "__main__":
    unittest.main()

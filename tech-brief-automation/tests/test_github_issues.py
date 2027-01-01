from __future__ import annotations

import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from techbrief.github_issues import (
    GitHubIssueError,
    GitHubIssueOutcomeUnknown,
    create_review_issue,
)


class FakeResponse:
    status = 201

    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


class GitHubIssueTests(unittest.TestCase):
    def setUp(self):
        self.draft = {
            "title": "A new AI chip",
            "content": "A source-based draft.\n\n#AI #TechBrief",
            "source": "Example News",
            "url": "https://example.com/story",
            "category": "artificial_intelligence",
            "score": 7.5,
        }

    def test_creates_issue_assigned_to_repo_owner_with_copy_and_preview(self):
        response_body = json.dumps(
            {
                "number": 42,
                "html_url": "https://github.com/owner/repo/issues/42",
            }
        ).encode()
        with patch(
            "techbrief.github_issues.urllib.request.urlopen",
            return_value=FakeResponse(response_body),
        ) as request:
            issue = create_review_issue(
                "owner/repo",
                "test-token",
                self.draft,
                "https://raw.githubusercontent.com/owner/repo/main/preview.png",
            )

        sent_request = request.call_args.args[0]
        payload = json.loads(sent_request.data)
        self.assertEqual(issue["number"], 42)
        self.assertEqual(payload["assignees"], ["owner"])
        self.assertIn(self.draft["content"], payload["body"])
        self.assertIn("https://raw.githubusercontent.com/owner/repo/main/preview.png", payload["body"])
        self.assertIn("@owner", payload["body"])
        self.assertEqual(sent_request.get_header("Authorization"), "Bearer test-token")

    def test_requires_repository_and_token(self):
        with self.assertRaisesRegex(GitHubIssueError, "missing or invalid"):
            create_review_issue(
                "owner/repo",
                "",
                self.draft,
                "https://raw.githubusercontent.com/owner/repo/main/preview.png",
            )

    def test_network_error_is_reported_as_unknown(self):
        with patch(
            "techbrief.github_issues.urllib.request.urlopen",
            side_effect=urllib.error.URLError("connection lost"),
        ):
            with self.assertRaisesRegex(GitHubIssueOutcomeUnknown, "outcome is unknown"):
                create_review_issue(
                    "owner/repo",
                    "test-token",
                    self.draft,
                    "https://raw.githubusercontent.com/owner/repo/main/preview.png",
                )


if __name__ == "__main__":
    unittest.main()

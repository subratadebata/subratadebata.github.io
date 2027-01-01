from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class GitHubIssueError(RuntimeError):
    pass


class GitHubIssueOutcomeUnknown(GitHubIssueError):
    pass


def create_review_issue(
    repository: str,
    token: str,
    draft: dict[str, Any],
    preview_url: str,
    timeout: int = 20,
) -> dict[str, Any]:
    owner, separator, repo_name = repository.partition("/")
    if (
        not separator
        or not owner
        or not repo_name
        or "/" in repo_name
        or not token
    ):
        raise GitHubIssueError("GitHub repository or Actions token is missing or invalid.")

    title_text = " ".join(str(draft["title"]).split())
    issue_title = f"Tech Brief draft: {title_text}"[:256]
    fence = "```"
    while fence in str(draft["content"]):
        fence += "`"
    body = (
        f"@{owner}, a new Tech Brief draft is ready for your review. "
        "It has not been posted to LinkedIn.\n\n"
        "## Copy-ready post\n"
        f"{fence}text\n{draft['content']}\n{fence}\n\n"
        "## Preview image\n"
        f"![Tech Brief preview image]({preview_url})\n\n"
        "## Source\n"
        f"[{draft['source']}]({draft['url']})\n\n"
        f"Category: `{draft['category']}`  \n"
        f"Score: `{draft['score']}`\n"
    )
    request = urllib.request.Request(
        f"https://api.github.com/repos/{urllib.parse.quote(owner, safe='')}/"
        f"{urllib.parse.quote(repo_name, safe='')}/issues",
        data=json.dumps(
            {
                "title": issue_title,
                "body": body,
                "assignees": [owner],
            }
        ).encode("utf-8"),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status != 201:
                raise GitHubIssueError(
                    f"GitHub returned HTTP {response.status} instead of creating the issue."
                )
            issue = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        if exc.code >= 500:
            raise GitHubIssueOutcomeUnknown(
                f"GitHub returned HTTP {exc.code}; check Issues before retrying."
            ) from exc
        raise GitHubIssueError(
            f"GitHub rejected the issue with HTTP {exc.code}; check Issues and workflow permissions."
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GitHubIssueOutcomeUnknown(
            "GitHub issue creation outcome is unknown; check Issues before retrying."
        ) from exc
    except (json.JSONDecodeError, TypeError) as exc:
        raise GitHubIssueOutcomeUnknown(
            "GitHub may have created the issue, but its response could not be verified."
        ) from exc

    if (
        not isinstance(issue, dict)
        or not isinstance(issue.get("number"), int)
        or not isinstance(issue.get("html_url"), str)
        or not issue["html_url"].startswith("https://github.com/")
    ):
        raise GitHubIssueOutcomeUnknown(
            "GitHub may have created the issue, but its response was incomplete."
        )
    return issue

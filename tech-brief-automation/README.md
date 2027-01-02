# Tech Brief

A free-first pipeline that collects fresh technology news from configured
RSS/Atom feeds, filters and scores stories, and creates public GitHub review
issues with source-linked drafts and original Tech Brief preview graphics. It
never publishes to LinkedIn; you review the issue and post manually if you
choose.

## What it does

- Reads the feed catalog in `config/feeds.json` and category keywords in
  `config/categories.json`.
- Keeps only dated articles within the configured freshness window.
- Categorizes and ranks articles using source credibility, freshness,
  category relevance, primary-source status, and impact-language signals.
- Uses article text—not a feed's broad category list—to assign a category;
  stories with no matching category terms are excluded from draft selection.
- Covers broad technology news and AI applications across banking, healthcare,
  retail, automotive, semiconductors, business sizes, and industrial automation.
- Records every fresh article's title, URL, source, category, score, and
  eligibility reason, together with per-feed status, in execution history.
- Deduplicates canonical article URLs and records article IDs in JSON history.
- Generates a professional post with a headline, concise source-based summary,
  audience-specific industry context, a discussion question, source link, and
  relevant hashtags. Healthcare-related articles include clinical validation,
  privacy, and oversight safeguards.
- Creates an original 1200 x 627 Tech Brief PNG and includes it in each review
  issue with copy-ready post text and the source link.
- Creates up to five assigned GitHub review issues per day, one per scheduled
  run, when fresh eligible stories are available.
- Records drafts, issue status, and run history in `data/`.

This intentionally uses templates instead of a paid AI service. The generated
draft summarizes only the RSS title and description; it does not claim that
those fields are independently fact-checked. Review the primary source before
publishing.

## Run locally

Requires Python 3.10 or newer and Pillow for branded PNG generation.

```powershell
cd tech-brief-automation
python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
python -m techbrief.main prepare
python -m unittest discover -s tests -v
```

Generated drafts are stored in `data/drafts.json`; issue delivery and run
records are in `data/published_news.json` and `data/execution_history.json`.
An article ID is the first 16 hex characters of the SHA-256 digest of its
normalized URL. Feed errors are logged individually; a failed feed does not
prevent collection from the others.

## GitHub issue notifications

No Gmail App Password or user-created GitHub secret is needed. The workflow
uses GitHub's automatically provided `GITHUB_TOKEN` only to create and assign
an issue. It does not publish to LinkedIn or send email through Gmail.

To receive GitHub notifications by email:

1. Confirm `debata.subrata@gmail.com` is added and verified in
   [GitHub email settings](https://github.com/settings/emails).
2. In [GitHub notification settings](https://github.com/settings/notifications),
   enable email notifications for issue assignments and mentions.
3. Ensure Issues are enabled for the repository.
4. Commit and push the workflow to the repository's default branch.

Each issue is assigned to and mentions the repository owner, so GitHub can
notify the account's verified email. Notification delivery depends on your
GitHub settings. The issue contains copy-ready post text and the branded image;
copy the text and manually create the LinkedIn Page post.

**Issues and preview images are public** because this repository is public. Do
not include private information in drafts.

### Issue delivery safety

The workflow commits an `issue_creating` reservation and preview image before
creating an issue. A successful issue is recorded as `issue_created`. If the
API result is uncertain, the draft is marked `issue_unknown` and is not
automatically retried; check the Issues page before taking action. Known
failures restore the draft for another attempt.

## GitHub Actions schedule and persistence

`.github/workflows/daily-news.yml` runs at **09:00, 12:00, 15:00, 18:00, and
21:00 India Standard Time** (03:30, 06:30, 09:30, 12:30, and 15:30 UTC).
Each run creates at most one issue for a fresh, eligible story. Five runs are
the maximum, not a guarantee. GitHub Actions schedules use UTC and can be
delayed.

The workflow commits draft state and preview images to the selected branch.
The repository must allow Actions to write contents; the workflow declares
`issues: write` for issue creation. Drafts, issue bodies, and preview images
are public in this repository.

## Configuration and operations

- Add, remove, or tune sources and credibility in `config/feeds.json`.
- Edit category matching terms in `config/categories.json`.
- Tune freshness, ranking threshold, and HTTP timeout in `config/settings.json`.
- Logs include feed names and issue status; no Gmail credentials are used.
- RSS metadata can be stale, incomplete, or wrong. Review the source and facts
  before publication; this is not a fact-checking service.

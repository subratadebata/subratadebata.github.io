from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from techbrief.core import Article, normalize_url, parse_datetime

IMPACT_TERMS = (
    "launch", "announces", "announced", "breakthrough", "first", "record",
    "acquisition", "partnership", "investment", "approval", "released",
    "introduces", "unveils", "production", "clinical trial", "regulation",
)


def _contains_keyword(text: str, keyword: str) -> bool:
    pattern = rf"(?<!\w){re.escape(keyword.strip())}(?!\w)"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _category_matches(text: str, categories: dict[str, list[str]]) -> list[tuple[int, str]]:
    matches = [
        (sum(1 for keyword in keywords if _contains_keyword(text, keyword)), name)
        for name, keywords in categories.items()
    ]
    return [match for match in matches if match[0] > 0]


def categorize(article: Article, categories: dict[str, list[str]]) -> str:
    matches = _category_matches(article.title, categories)
    if not matches:
        matches = _category_matches(article.description[:500], categories)
    if matches:
        return max(matches, key=lambda match: match[0])[1]
    return "uncategorized"


def rank(
    article: Article,
    category_keywords: dict[str, list[str]],
    now: datetime | None = None,
) -> float:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    published = parse_datetime(article.published_at)
    age_hours = max(0.0, (now - published).total_seconds() / 3600) if published else 10**6
    freshness = max(0.0, 4.0 - age_hours / 24)
    text = f"{article.title} {article.description}".lower()
    relevant_terms = category_keywords.get(article.category, [])
    relevance = min(3.0, sum(1 for word in relevant_terms if _contains_keyword(text, word)) * 0.5)
    impact = min(2.0, sum(0.5 for term in IMPACT_TERMS if term in text))
    credibility = min(2.0, max(0.0, article.credibility - 3) * 0.5)
    primary_bonus = 1.0 if article.primary else 0.0
    return round(freshness + relevance + impact + credibility + primary_bonus, 2)


def score_articles(
    articles: list[Article],
    categories: dict[str, list[str]],
    now: datetime | None = None,
) -> list[Article]:
    unique: dict[str, Article] = {}
    for article in articles:
        key = normalize_url(article.url)
        if key in unique:
            continue
        category = categorize(article, categories)
        ranked = Article(
            **{
                **article.__dict__,
                "category": category,
            }
        )
        ranked = Article(**{**ranked.__dict__, "score": rank(ranked, categories, now)})
        unique[key] = ranked
    return sorted(unique.values(), key=lambda article: (article.score, article.published_at), reverse=True)


def process_articles(
    articles: list[Article],
    categories: dict[str, list[str]],
    minimum_score: float,
    now: datetime | None = None,
) -> list[Article]:
    return [
        article
        for article in score_articles(articles, categories, now)
        if article.score >= minimum_score
    ]

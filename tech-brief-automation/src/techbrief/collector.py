from __future__ import annotations

import logging
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

from techbrief.core import Article, clean_text, parse_datetime

LOGGER = logging.getLogger(__name__)


def _text(node: ET.Element, *names: str) -> str:
    children = list(node)
    for namespaced in (False, True):
        for name in names:
            for child in children:
                local_name = child.tag.rsplit("}", 1)[-1].lower()
                has_namespace = child.tag.startswith("{")
                if (
                    local_name == name
                    and has_namespace == namespaced
                    and child.text
                    and child.text.strip()
                ):
                    return child.text.strip()
    return ""


def _link(node: ET.Element) -> str:
    for child in node:
        if child.tag.rsplit("}", 1)[-1].lower() != "link":
            continue
        href = child.attrib.get("href")
        if href and child.attrib.get("rel", "alternate") == "alternate":
            return href.strip()
        if child.text:
            return child.text.strip()
    return ""


def parse_feed(xml_data: bytes, source: dict[str, Any]) -> list[Article]:
    root = ET.fromstring(xml_data)
    items = [
        element
        for element in root.iter()
        if element.tag.rsplit("}", 1)[-1].lower() in {"item", "entry"}
    ]
    results = []
    for item in items:
        title = clean_text(_text(item, "title"))
        url = _link(item)
        published = _text(item, "pubdate", "published", "updated", "date")
        description = clean_text(_text(item, "description", "summary", "content", "encoded"))
        if not title or not url:
            continue
        parsed_date = parse_datetime(published)
        results.append(
            Article(
                title=title,
                description=description[:4000],
                source=source["name"],
                url=url,
                published_at=parsed_date.isoformat() if parsed_date else "",
                category="",
                credibility=int(source.get("credibility", 3)),
                primary=bool(source.get("primary", False)),
            )
        )
    return results


def collect_with_report(
    feeds: list[dict[str, Any]],
    timeout: int,
    user_agent: str,
    max_age_days: int,
    now: datetime | None = None,
) -> tuple[list[Article], list[dict[str, Any]]]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    cutoff = now - timedelta(days=max_age_days)

    def collect_feed(feed: dict[str, Any]) -> tuple[list[Article], dict[str, Any]]:
        request = urllib.request.Request(
            feed["url"],
            headers={"User-Agent": user_agent, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                parsed = parse_feed(response.read(), feed)
        except (urllib.error.URLError, TimeoutError, ET.ParseError, OSError, ValueError) as exc:
            LOGGER.warning("Could not collect feed %s: %s", feed.get("name", "unknown"), exc)
            return [], {
                "name": feed.get("name", "unknown"),
                "url": feed.get("url", ""),
                "status": "error",
                "error": str(exc),
                "fresh_articles": 0,
            }
        fresh_articles = []
        for article in parsed:
            published = parse_datetime(article.published_at)
            if not published or published > now or published < cutoff:
                continue
            fresh_articles.append(article)
        return fresh_articles, {
            "name": feed.get("name", "unknown"),
            "url": feed.get("url", ""),
            "status": "ok",
            "fresh_articles": len(fresh_articles),
        }

    with ThreadPoolExecutor(max_workers=min(5, max(1, len(feeds)))) as executor:
        results = list(executor.map(collect_feed, feeds))
    articles = [article for feed_articles, _ in results for article in feed_articles]
    feed_reports = [report for _, report in results]
    return articles, feed_reports


def collect(
    feeds: list[dict[str, Any]],
    timeout: int,
    user_agent: str,
    max_age_days: int,
    now: datetime | None = None,
) -> list[Article]:
    articles, _ = collect_with_report(feeds, timeout, user_agent, max_age_days, now)
    return articles

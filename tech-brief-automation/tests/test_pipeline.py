from __future__ import annotations

import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timezone
from email.utils import format_datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from techbrief.card import HEIGHT, WIDTH, render_branded_card
from techbrief.collector import collect_with_report, parse_feed
from techbrief.core import Article, normalize_url
from techbrief.generator import generate_post, preview_description
from techbrief.process import categorize, process_articles, score_articles
from techbrief.storage import JsonStore


class FakeFeedResponse:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.content


class PipelineTests(unittest.TestCase):
    def test_parses_rss_and_atom_dates_and_links(self):
        rss = b"""<rss><channel><item><title>AI launch</title><description><![CDATA[<b>Useful</b> news]]></description><link>https://example.com/story</link><pubDate>Thu, 01 Jan 2026 09:00:00 GMT</pubDate></item></channel></rss>"""
        atom = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>New chip</title><link href="https://example.com/chip" rel="alternate"/><updated>2026-01-01T09:00:00Z</updated><summary>Foundry update</summary></entry></feed>"""
        source = {"name": "Test", "credibility": 5, "primary": True}
        self.assertEqual(parse_feed(rss, source)[0].description, "Useful news")
        atom_article = parse_feed(atom, source)[0]
        self.assertEqual(atom_article.url, "https://example.com/chip")
        self.assertTrue(atom_article.published_at.endswith("+00:00"))

    def test_prefers_rss_description_over_namespaced_image_alt_text(self):
        feed = b"""<rss xmlns:media="http://search.yahoo.com/mrss/"><channel><item><title>AI product update</title><link>https://example.com/ai</link><media:description>Blue graphic with a model name</media:description><description>&lt;img src="https://example.com/image"&gt;The new AI model is available to researchers.</description><pubDate>Thu, 01 Jan 2026 09:00:00 GMT</pubDate></item></channel></rss>"""
        article = parse_feed(feed, {"name": "Test"})[0]
        self.assertEqual(article.description, "The new AI model is available to researchers.")

    def test_deduplicates_tracking_urls_and_ranks_relevant_stories(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        first = Article("AI breakthrough launch", "Generative AI", "Source", "https://example.com/a?utm_source=x", now.isoformat(), "", 5, True)
        duplicate = Article("duplicate", "", "Source", "https://example.com/a", now.isoformat(), "", 5, True)
        categories = {"artificial_intelligence": ["AI", "generative AI"]}
        results = process_articles([first, duplicate], categories, 0, now)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].category, "artificial_intelligence")
        self.assertGreater(results[0].score, 0)
        self.assertEqual(normalize_url(first.url), normalize_url(duplicate.url))

    def test_scored_articles_include_stories_below_the_eligibility_threshold(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        article = Article(
            "A routine update", "No category keywords here.", "Source",
            "https://example.com/update", now.isoformat(), "", 3, False,
        )
        categories = {"artificial_intelligence": ["AI"]}
        feeds = [{"name": "Source", "categories": ["artificial_intelligence"]}]

        scored = score_articles([article], categories, now)
        eligible = process_articles([article], categories, 5, now)

        self.assertEqual(len(scored), 1)
        self.assertLess(scored[0].score, 5)
        self.assertEqual(eligible, [])

    def test_category_uses_article_content_not_feed_fallback(self):
        categories = {
            "semiconductors": ["chip", "semiconductor"],
            "emerging_technology": ["fusion", "tokamak"],
        }
        fusion_story = Article(
            "Engineering milestones",
            "Fusion reactors may demonstrate net energy generation.",
            "IEEE",
            "https://example.com/fusion",
            "2026-01-01T00:00:00+00:00",
            "",
            4,
            False,
        )
        unrelated_story = Article(
            "A family board game",
            "A new game teaches basic computer science.",
            "IEEE",
            "https://example.com/game",
            "2026-01-01T00:00:00+00:00",
            "",
            4,
            False,
        )

        self.assertEqual(
            categorize(fusion_story, categories),
            "emerging_technology",
        )
        self.assertEqual(
            categorize(unrelated_story, categories),
            "uncategorized",
        )

    def test_expanded_categories_cover_requested_technology_topics(self):
        categories_path = Path(__file__).resolve().parents[1] / "config" / "categories.json"
        categories = json.loads(categories_path.read_text(encoding="utf-8"))
        examples = (
            (
                "Technology news for small businesses and large enterprises",
                "information_technology",
            ),
            ("AI in banking: automating fraud detection", "artificial_intelligence"),
            ("AI supports clinical diagnosis in healthcare", "healthcare_technology"),
            ("Retailers use AI to improve product recommendations", "artificial_intelligence"),
            ("Wafer fabrication advances semiconductor packaging", "semiconductors"),
            ("Robotic process automation scales factory operations", "emerging_technology"),
            (
                "Automotive AI for advanced driver assistance",
                "automotive_technology",
            ),
        )

        for title, expected_category in examples:
            with self.subTest(title=title):
                article = Article(
                    title, "", "Source", "https://example.com/story",
                    "2026-01-01T00:00:00+00:00", "", 4, False,
                )
                self.assertEqual(categorize(article, categories), expected_category)

    def test_headline_category_takes_precedence_over_secondary_topics(self):
        categories = {
            "artificial_intelligence": ["AI"],
            "semiconductors": ["semiconductor", "chip"],
            "emerging_technology": ["fusion", "tokamak"],
        }
        article = Article(
            "Fusion reactor milestone",
            "A fusion experiment progresses. The article also mentions semiconductor chips.",
            "IEEE",
            "https://example.com/fusion",
            "2026-01-01T00:00:00+00:00",
            "",
            4,
            False,
        )
        self.assertEqual(categorize(article, categories), "emerging_technology")

    def test_ai_keyword_matches_a_standalone_token_not_other_words(self):
        categories = {"artificial_intelligence": ["AI"]}
        article = Article(
            "AI update",
            "A standalone mention of AI.",
            "Source",
            "https://example.com/ai",
            "2026-01-01T00:00:00+00:00",
            "",
            5,
            True,
        )
        non_ai_article = Article(
            "Said update",
            "This article discusses a topic.",
            "Source",
            "https://example.com/said",
            "2026-01-01T00:00:00+00:00",
            "",
            5,
            True,
        )

        self.assertEqual(categorize(article, categories), "artificial_intelligence")
        self.assertEqual(categorize(non_ai_article, categories), "uncategorized")

    def test_collection_report_records_fresh_items_and_feed_failures(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        published = format_datetime(now)
        feed_xml = (
            "<rss><channel><item>"
            "<title>AI model update</title>"
            "<description>Research update</description>"
            "<link>https://example.com/ai</link>"
            f"<pubDate>{published}</pubDate>"
            "</item></channel></rss>"
        ).encode()
        feeds = [
            {"name": "Good feed", "url": "https://example.com/good"},
            {"name": "Broken feed", "url": "https://example.com/broken"},
        ]

        def open_feed(request, timeout):
            if request.full_url.endswith("/broken"):
                raise urllib.error.URLError("unavailable")
            return FakeFeedResponse(feed_xml)

        with patch("techbrief.collector.urllib.request.urlopen", side_effect=open_feed):
            articles, report = collect_with_report(feeds, 2, "test", 3, now)

        self.assertEqual([article.title for article in articles], ["AI model update"])
        self.assertEqual(report[0]["status"], "ok")
        self.assertEqual(report[0]["fresh_articles"], 1)
        self.assertEqual(report[1]["status"], "error")
        self.assertIn("unavailable", report[1]["error"])

    def test_generated_post_uses_source_and_does_not_invent_facts(self):
        article = Article(
            "A new clinical AI study — early results", "Researchers announced a study.", "Source",
            "https://example.com/study", "2026-01-01T00:00:00+00:00",
            "healthcare_technology", 5, True,
        )
        post = generate_post(article)
        self.assertIn("A new clinical AI study: early results", post)
        self.assertNotIn("—", post)
        self.assertIn(article.url, post)
        self.assertIn(article.description, post)
        self.assertIn("clinical validation", post)
        self.assertIn("clinician oversight", post)
        self.assertIn("Why it matters for healthcare leaders and clinical teams:", post)
        self.assertIn("Read more:", post)
        self.assertNotIn("Business idea to explore:", post)
        self.assertNotIn("95%", post)

    def test_branded_preview_is_a_valid_linkedin_sized_png(self):
        article = Article(
            "A new AI platform — built for clinical teams",
            "Researchers describe a new platform for healthcare teams.",
            "Source",
            "https://example.com/ai",
            "2026-01-01T00:00:00+00:00",
            "healthcare_technology",
            5,
            True,
        )
        card = render_branded_card(article)
        with Image.open(BytesIO(card)) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (WIDTH, HEIGHT))
            image.verify()
        self.assertLessEqual(len(preview_description(article)), 200)
        self.assertNotIn("—", preview_description(article))

    def test_ai_healthcare_story_keeps_clinical_safeguards(self):
        article = Article(
            "AI medical imaging assistant enters a clinical study",
            "The diagnostic tool is being evaluated by clinicians.",
            "Source",
            "https://example.com/medical-ai",
            "2026-01-01T00:00:00+00:00",
            "artificial_intelligence",
            5,
            True,
        )
        post = generate_post(article)
        self.assertIn("clinical validation", post)
        self.assertIn("clinician oversight", post)
        self.assertIn("#HealthTech", post)
        self.assertNotIn("Business idea to explore:", post)

    def test_json_store_writes_and_reads_durable_records(self):
        with tempfile.TemporaryDirectory() as directory:
            store = JsonStore(Path(directory))
            store.save_history([{"article_id": "abc"}])
            store.save_drafts({"abc": {"status": "review_pending"}})
            self.assertEqual(store.history()[0]["article_id"], "abc")
            self.assertEqual(store.drafts()["abc"]["status"], "review_pending")


if __name__ == "__main__":
    unittest.main()

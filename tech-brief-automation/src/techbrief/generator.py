from __future__ import annotations

import re

from techbrief.core import Article

CATEGORY_INSIGHTS = {
    "artificial_intelligence": "The key question is how this capability performs in real workflows: reliability, governance and measurable usefulness will determine its lasting value.",
    "semiconductors": "This matters because advances in chip design and manufacturing shape computing capacity, supply resilience and the cost of deploying new technology.",
    "healthcare_technology": "In healthcare, potential value depends on clinical validation and evidence, clinician oversight, patient safety, privacy and fit with care workflows.",
    "automotive_technology": "For mobility, progress is measured not only by capability but also by safety, affordability, infrastructure and readiness for real-world conditions.",
    "information_technology": "For organizations, the impact will depend on security, interoperability, operating cost and how well the technology fits existing systems.",
    "emerging_technology": "The broader significance will become clearer as the technology moves from promising demonstrations toward dependable, practical deployment.",
}

CATEGORY_AUDIENCES = {
    "artificial_intelligence": "AI teams and technology leaders",
    "semiconductors": "chip and semiconductor teams",
    "healthcare_technology": "healthcare leaders and clinical teams",
    "automotive_technology": "automotive and mobility teams",
    "information_technology": "IT leaders",
    "emerging_technology": "technology leaders",
}

CATEGORY_QUESTIONS = {
    "artificial_intelligence": "What will matter most for adoption: reliability, governance or measurable value?",
    "semiconductors": "Which constraint matters most in practice: performance, cost or supply resilience?",
    "healthcare_technology": "Where could this support care, and what evidence should be required before use?",
    "automotive_technology": "Which factor will shape adoption most: safety, affordability or infrastructure?",
    "information_technology": "What should teams evaluate first: security, integration, reliability or cost?",
    "emerging_technology": "What real-world milestone would show that this technology is ready to scale?",
}

CATEGORY_HASHTAGS = {
    "artificial_intelligence": "#ArtificialIntelligence #AI",
    "semiconductors": "#Semiconductors #Chips",
    "healthcare_technology": "#HealthTech #Healthcare",
    "automotive_technology": "#Automotive #Mobility",
    "information_technology": "#Technology #IT",
    "emerging_technology": "#EmergingTech #Innovation",
}

HEALTHCARE_TERMS = (
    "healthcare",
    "medical",
    "clinical",
    "diagnostic",
    "drug discovery",
    "patient",
    "health tech",
)


def _clean_punctuation(value: str, headline: bool = False) -> str:
    em_dash_replacement = ":" if headline else ","
    value = value.replace("—", em_dash_replacement).replace("–", "-")
    return re.sub(r"\s+:", ":", value) if headline else value


def _summary(article: Article, limit: int) -> str:
    summary = article.description or (
        "The source announcement provides the primary details; follow the link below for the full context."
    )
    if len(summary) > limit:
        excerpt = summary[:limit]
        sentence_end = max(excerpt.rfind(". "), excerpt.rfind("! "), excerpt.rfind("? "))
        if sentence_end >= limit // 2:
            summary = excerpt[: sentence_end + 1]
        else:
            summary = excerpt.rsplit(" ", 1)[0] + "..."
    return _clean_punctuation(summary)


def preview_description(article: Article) -> str:
    return _summary(article, 200)


def generate_post(article: Article) -> str:
    summary = _summary(article, 600)
    headline = _clean_punctuation(article.title, headline=True)
    article_text = f"{article.title} {article.description}".lower()
    healthcare_related = article.category == "healthcare_technology" or any(
        term in article_text for term in HEALTHCARE_TERMS
    )
    insight_category = "healthcare_technology" if healthcare_related else article.category
    insight = CATEGORY_INSIGHTS.get(insight_category, CATEGORY_INSIGHTS["emerging_technology"])
    audience = CATEGORY_AUDIENCES.get(insight_category, CATEGORY_AUDIENCES["emerging_technology"])
    question = CATEGORY_QUESTIONS.get(
        insight_category, CATEGORY_QUESTIONS["emerging_technology"]
    )
    hashtags = CATEGORY_HASHTAGS.get(article.category, "#Technology #Innovation")
    if healthcare_related and article.category != "healthcare_technology":
        hashtags += " #HealthTech"
    return (
        f"{headline}\n\n"
        f"{summary}\n\n"
        f"Why it matters for {audience}:\n{insight}\n\n"
        f"{question}\n\n"
        f"Read more: {article.url}\n\n"
        f"{hashtags} #TechBrief"
    )

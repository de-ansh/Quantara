"""An AI summary of one exchange filing: headline, the key point, category, sentiment and a short summary.

Made for filings on held or watched stocks only (each costs a model call), from the filing's own PDF.
"""

import json
from typing import Any

from openai import AsyncOpenAI, OpenAIError

from app.core.config import settings
from app.core.logging import get_logger
from app.providers.filing import FilingError, fetch_filing_text

logger = get_logger(__name__)

MAX_CHARS = 12_000  # the substance of a filing is in its first pages; the rest is annexures
SENTIMENTS = ("Positive", "Neutral", "Negative")
CATEGORIES = (
    "Financial Results", "Order/Contract", "Partnership/JV", "Acquisition/Merger", "Fundraise", "Dividend",
    "Board Meeting", "Management Change", "Credit Rating", "Investor Meet", "Insider Trading / SAST",
    "Shareholders Meeting", "Press Release", "Regulatory/Legal", "General Updates",
)

_PROMPT = f"""You summarise one stock-exchange filing by an Indian listed company for a retail investor.
Use only the filing text. Reply as JSON with keys:
"headline" (at most 10 words, what happened, e.g. "Example Ltd wins ₹500 crore rail order"),
"hook" (one short sentence: the single most notable fact, with a number when the filing gives one),
"category" (exactly one of: {", ".join(CATEGORIES)}),
"sentiment" ("Positive", "Neutral" or "Negative": what this means for shareholders; routine compliance is Neutral),
"summary" (one or two plain sentences on what the company announced).
No advice, no price predictions, nothing the filing doesn't say."""


async def summarize_filing(link: str, subject: str | None) -> dict[str, Any] | None:
    """The filing's summary fields (ai_*), or None when its PDF can't be read or the model fails."""
    try:
        text = await fetch_filing_text(link, follow_page=False)
    except FilingError as e:
        logger.warning(f"Filing PDF unreadable for a summary: {e}")
        return None
    try:
        resp = await AsyncOpenAI(api_key=settings.openai_api_key, timeout=60.0).chat.completions.create(
            model=settings.openai_model, temperature=0.1, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": _PROMPT},
                      {"role": "user", "content": f"Subject: {subject or ''}\n\n{text[:MAX_CHARS]}"}],
        )
        parsed = json.loads(resp.choices[0].message.content or "{}")
    except (OpenAIError, json.JSONDecodeError) as e:
        logger.warning(f"Filing summary failed: {type(e).__name__}")
        return None
    if not isinstance(parsed, dict) or not str(parsed.get("headline") or "").strip():
        return None
    clip = lambda key, n: str(parsed.get(key) or "").strip()[:n] or None  # noqa: E731
    return {
        "ai_headline": clip("headline", 200), "ai_hook": clip("hook", 300),
        "ai_category": parsed.get("category") if parsed.get("category") in CATEGORIES else None,
        "ai_sentiment": parsed.get("sentiment") if parsed.get("sentiment") in SENTIMENTS else None,
        "ai_summary": clip("summary", 1000),
    }

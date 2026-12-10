"""The AI summary of one filing: fields checked against the allowed values, failures give None."""

import json
from types import SimpleNamespace

import pytest

from app.providers.filing import FilingError
from app.services import filing_summary


def _model(reply: dict):
    class Completions:
        async def create(self, **kwargs):
            assert "Subject: Press release" in kwargs["messages"][1]["content"]
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(reply)))])

    class Client:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=Completions())

    return Client


@pytest.mark.asyncio
async def test_summary_keeps_allowed_values_only(monkeypatch):
    async def text(url, follow_page=True):
        return "Example Labs Limited has extended its multi-year partnership..."

    monkeypatch.setattr(filing_summary, "fetch_filing_text", text)
    monkeypatch.setattr(filing_summary, "AsyncOpenAI", _model({
        "headline": "Example Labs extends partnership", "hook": "Multi-year renewal", "category": "Partnership/JV",
        "sentiment": "Very good", "summary": "It continues.",
    }))
    out = await filing_summary.summarize_filing("https://example.com/a.pdf", "Press release")
    assert out == {"ai_headline": "Example Labs extends partnership", "ai_hook": "Multi-year renewal",
                   "ai_category": "Partnership/JV", "ai_sentiment": None, "ai_summary": "It continues."}

    monkeypatch.setattr(filing_summary, "AsyncOpenAI", _model({"headline": "", "category": "Made up"}))
    assert await filing_summary.summarize_filing("https://example.com/a.pdf", "Press release") is None


@pytest.mark.asyncio
async def test_unreadable_pdf_gives_no_summary(monkeypatch):
    async def unreadable(url, follow_page=True):
        raise FilingError("not a PDF")

    monkeypatch.setattr(filing_summary, "fetch_filing_text", unreadable)
    assert await filing_summary.summarize_filing("https://example.com/a.pdf", "Press release") is None

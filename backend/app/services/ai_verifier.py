"""AI Progress Verification.

Reads a freelancer's submission (notes, repo URL, uploaded file names) against
the milestone's description and produces a progress score + recommendation
for the client to read before deciding. This is advisory only — nothing here
writes to Escrow/Payment tables, and the client's decision endpoint doesn't
require the AI recommendation to match what the client chooses.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal

import httpx

from app.core.config import settings
from app.models.enums import AIRecommendation

OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"

SYSTEM_PROMPT = (
    "You are a neutral progress verification assistant for a freelance escrow "
    "platform. Given a milestone's requirements and a freelancer's submission "
    "(notes, repo URL, uploaded file names), assess how complete the work "
    "appears. Respond ONLY with a JSON object of the form: "
    '{"progress_score": number (0-100), "recommendation": "complete" | '
    '"partial" | "needs_revision", "summary": string (2-4 sentences, neutral, '
    "specific about what's present and what's missing)}. Do not include any "
    "text outside the JSON object. You are advisory only — the client makes "
    "the final call, so avoid definitive language like 'must' or 'should "
    "reject'; describe what you observe."
)


class AIVerifierError(Exception):
    """Raised when progress verification fails (bad AI response, network error)."""


@dataclass
class VerificationResult:
    progress_score: Decimal
    recommendation: AIRecommendation
    summary: str
    ai_generated: bool


def _heuristic_score(
    submission_notes: str, repo_url: str | None, file_count: int
) -> VerificationResult:
    """Deterministic fallback used when OPENAI_API_KEY isn't configured.

    Intentionally crude — it only checks *presence* of a submission (notes
    length, a repo link, at least one uploaded file), not quality. It exists
    so the platform is usable without an AI key, not to replace a human (or
    real AI) judgment call. The summary says so explicitly.
    """
    score = Decimal("0")
    notes_len = len(submission_notes.strip())
    if notes_len >= 100:
        score += Decimal("40")
    elif notes_len >= 20:
        score += Decimal("20")

    if repo_url:
        score += Decimal("30")

    if file_count >= 1:
        score += Decimal("30")

    score = min(score, Decimal("100"))

    if score >= 80:
        recommendation = AIRecommendation.COMPLETE
    elif score >= 40:
        recommendation = AIRecommendation.PARTIAL
    else:
        recommendation = AIRecommendation.NEEDS_REVISION

    summary = (
        "Automated (non-AI) check: no OPENAI_API_KEY is configured, so this is a "
        "presence check only — it confirms submission notes, a repo link, and "
        f"file uploads exist, not that the work is correct. Found {file_count} "
        f"file(s), {'a repo link' if repo_url else 'no repo link'}, and "
        f"{notes_len} characters of notes. A human review is recommended "
        "before relying on this score."
    )
    return VerificationResult(
        progress_score=score, recommendation=recommendation, summary=summary, ai_generated=False
    )


def _parse_openai_verification(raw_content: str) -> VerificationResult:
    try:
        parsed = json.loads(raw_content)
        score = Decimal(str(parsed["progress_score"]))
        recommendation = AIRecommendation(parsed["recommendation"])
        summary = str(parsed["summary"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise AIVerifierError(f"AI returned an unparseable verification result: {exc}") from exc

    if not (Decimal("0") <= score <= Decimal("100")):
        raise AIVerifierError("AI progress score out of range 0-100")

    return VerificationResult(
        progress_score=score, recommendation=recommendation, summary=summary, ai_generated=True
    )


def analyze_submission(
    milestone_title: str,
    milestone_description: str,
    submission_notes: str,
    repo_url: str | None,
    file_names: list[str],
) -> VerificationResult:
    if not settings.OPENAI_API_KEY:
        return _heuristic_score(submission_notes, repo_url, len(file_names))

    user_content = (
        f"Milestone: {milestone_title}\n"
        f"Requirements: {milestone_description}\n"
        f"Freelancer submission notes: {submission_notes}\n"
        f"Repository URL: {repo_url or 'none provided'}\n"
        f"Uploaded files: {', '.join(file_names) if file_names else 'none'}"
    )

    try:
        response = httpx.post(
            OPENAI_CHAT_COMPLETIONS_URL,
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
            },
            timeout=30.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError) as exc:
        raise AIVerifierError(f"AI verification request failed: {exc}") from exc

    return _parse_openai_verification(content)

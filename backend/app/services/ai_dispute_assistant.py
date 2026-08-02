"""AI Dispute Assistant.

When a dispute is opened, generates a neutral summary comparing the
milestone's original requirements, what the freelancer actually submitted,
and the client's stated feedback/reason for disputing. This is read by a
human (client, freelancer, or eventually an admin in the Admin module) to
get oriented quickly — it never resolves a dispute or moves money itself.
"""

from __future__ import annotations

import httpx

from app.core.config import settings

OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"

SYSTEM_PROMPT = (
    "You are a neutral dispute-summary assistant for a freelance escrow "
    "platform. You will be given a milestone's requirements, what the "
    "freelancer submitted, and the client's stated reason for disputing. "
    "Write a short, neutral, factual summary (3-5 sentences) that a human "
    "arbiter can read to get oriented quickly. Do not take a side, do not "
    "recommend a resolution, and do not use loaded language. Just lay out "
    "what was asked for, what was delivered, and where the disagreement is. "
    "Respond with plain text only, no JSON, no markdown."
)


class AIDisputeAssistantError(Exception):
    """Raised when dispute summary generation fails."""


def _fallback_summary(
    requirements: str, submitted_work: str, client_feedback: str, dispute_reason: str
) -> str:
    """Used when OPENAI_API_KEY isn't configured. Purely structural — just
    lays the three inputs side by side rather than synthesizing them, and
    says so, so nobody mistakes it for an analyzed summary."""
    return (
        "Automated (non-AI) summary: no OPENAI_API_KEY is configured, so this is "
        "a structural side-by-side, not an analyzed summary.\n\n"
        f"Requirements: {requirements}\n\n"
        f"Submitted work: {submitted_work}\n\n"
        f"Client feedback (if any): {client_feedback or 'none recorded'}\n\n"
        f"Stated reason for dispute: {dispute_reason}"
    )


def generate_dispute_summary(
    requirements: str, submitted_work: str, client_feedback: str, dispute_reason: str
) -> tuple[str, bool]:
    """Returns (summary, ai_generated)."""
    if not settings.OPENAI_API_KEY:
        summary = _fallback_summary(requirements, submitted_work, client_feedback, dispute_reason)
        return summary, False

    user_content = (
        f"Requirements: {requirements}\n\n"
        f"Submitted work: {submitted_work}\n\n"
        f"Client feedback so far: {client_feedback or 'none recorded'}\n\n"
        f"Stated reason for dispute: {dispute_reason}"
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
                "temperature": 0.2,
            },
            timeout=30.0,
        )
        response.raise_for_status()
        content = str(response.json()["choices"][0]["message"]["content"]).strip()
    except (httpx.HTTPError, KeyError, IndexError) as exc:
        raise AIDisputeAssistantError(f"AI dispute summary request failed: {exc}") from exc

    if not content:
        raise AIDisputeAssistantError("AI returned an empty dispute summary")

    return content, True

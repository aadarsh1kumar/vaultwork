"""AI Project Planner.

Turns a client's free-text project description + budget into a set of
milestones (title, description, payment percentage, estimated duration).

Important boundary: this service only ever *proposes* milestones. Nothing
here writes to the database or touches money — the caller (the projects
route) is responsible for persisting the client-approved result, and the
Escrow/Payment tables are never touched by AI-generated content directly.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

import httpx

from app.core.config import settings

OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"

SYSTEM_PROMPT = (
    "You are a project planning assistant for a freelance escrow platform. "
    "Given a project description and total budget, break the project into "
    "3 to 6 sequential milestones. Respond ONLY with a JSON object of the "
    'form: {"milestones": [{"title": str, "description": str, '
    '"payment_percentage": number}], "estimated_duration_days": int}. '
    "Percentages across all milestones must sum to exactly 100. "
    "Do not include any text outside the JSON object."
)


class AIPlannerError(Exception):
    """Raised when milestone generation fails (bad AI response, network error, etc)."""


@dataclass
class MilestonePlan:
    title: str
    description: str
    payment_percentage: Decimal
    amount: Decimal


@dataclass
class AIPlanResult:
    milestones: list[MilestonePlan]
    estimated_duration_days: int
    ai_generated: bool  # False when produced by the offline fallback template
    raw_response: str = field(default="")


_FALLBACK_TEMPLATE = [
    (
        "Discovery & Planning",
        "Requirements finalized, technical approach and scope agreed.",
        Decimal("20"),
    ),
    (
        "Core Development",
        "Primary features implemented per the agreed scope.",
        Decimal("50"),
    ),
    (
        "Testing & Revisions",
        "Bugs fixed, feedback incorporated, edge cases handled.",
        Decimal("20"),
    ),
    (
        "Final Delivery & Handover",
        "Final deliverable handed over with documentation.",
        Decimal("10"),
    ),
]


def _amounts_from_percentages(
    budget: Decimal, percentages: list[Decimal]
) -> list[Decimal]:
    """Split budget by percentage, adjusting the last entry to absorb rounding
    so amounts always sum exactly to budget (to the cent)."""
    amounts = [
        (budget * pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        for pct in percentages
    ]
    drift = budget - sum(amounts)
    if amounts:
        amounts[-1] += drift
    return amounts


def _fallback_plan(budget: Decimal) -> AIPlanResult:
    percentages = [pct for _, _, pct in _FALLBACK_TEMPLATE]
    amounts = _amounts_from_percentages(budget, percentages)
    milestones = [
        MilestonePlan(title=title, description=desc, payment_percentage=pct, amount=amount)
        for (title, desc, pct), amount in zip(_FALLBACK_TEMPLATE, amounts, strict=True)
    ]
    return AIPlanResult(
        milestones=milestones,
        estimated_duration_days=21,
        ai_generated=False,
        raw_response="fallback_template:no_openai_api_key_configured",
    )


def _parse_openai_plan(raw_content: str, budget: Decimal) -> AIPlanResult:
    try:
        parsed = json.loads(raw_content)
        raw_milestones = parsed["milestones"]
        duration = int(parsed["estimated_duration_days"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise AIPlannerError(f"AI returned an unparseable plan: {exc}") from exc

    if not (3 <= len(raw_milestones) <= 6):
        raise AIPlannerError("AI plan must contain between 3 and 6 milestones")

    percentages = [Decimal(str(m["payment_percentage"])) for m in raw_milestones]
    if abs(sum(percentages) - Decimal("100")) > Decimal("0.5"):
        raise AIPlannerError("AI milestone percentages do not sum to ~100")

    amounts = _amounts_from_percentages(budget, percentages)
    milestones = [
        MilestonePlan(
            title=str(m["title"])[:255],
            description=str(m["description"]),
            payment_percentage=pct,
            amount=amount,
        )
        for m, pct, amount in zip(raw_milestones, percentages, amounts, strict=True)
    ]
    return AIPlanResult(
        milestones=milestones,
        estimated_duration_days=duration,
        ai_generated=True,
        raw_response=raw_content,
    )


def generate_milestones(description: str, budget: Decimal) -> AIPlanResult:
    """Generate a milestone plan for a project.

    Falls back to a deterministic 4-milestone template when OPENAI_API_KEY
    isn't configured, so the platform is usable without an AI key. When a
    key *is* configured but the call fails or returns something we can't
    parse, we raise AIPlannerError rather than silently falling back —
    a client should know their milestones weren't AI-generated, not be
    handed a template while believing otherwise.
    """
    if not settings.OPENAI_API_KEY:
        return _fallback_plan(budget)

    try:
        response = httpx.post(
            OPENAI_CHAT_COMPLETIONS_URL,
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"Project description: {description}\nTotal budget: {budget}",
                    },
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.3,
            },
            timeout=30.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError) as exc:
        raise AIPlannerError(f"AI planner request failed: {exc}") from exc

    return _parse_openai_plan(content, budget)

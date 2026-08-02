from decimal import Decimal

from app.services.ai_planner import (
    AIPlannerError,
    _parse_openai_plan,
    generate_milestones,
)


def test_fallback_plan_used_when_no_api_key(monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    result = generate_milestones("Build me a website", Decimal("1000.00"))

    assert result.ai_generated is False
    assert len(result.milestones) == 4
    assert sum(m.payment_percentage for m in result.milestones) == Decimal("100")


def test_fallback_plan_amounts_sum_to_budget_exactly(monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    budget = Decimal("999.99")
    result = generate_milestones("Anything", budget)

    assert sum(m.amount for m in result.milestones) == budget


def test_parse_openai_plan_valid_response():
    raw = (
        '{"milestones": ['
        '{"title": "A", "description": "a", "payment_percentage": 50},'
        '{"title": "B", "description": "b", "payment_percentage": 30},'
        '{"title": "C", "description": "c", "payment_percentage": 20}'
        '], "estimated_duration_days": 14}'
    )
    result = _parse_openai_plan(raw, Decimal("500.00"))

    assert result.ai_generated is True
    assert result.estimated_duration_days == 14
    assert len(result.milestones) == 3
    assert sum(m.amount for m in result.milestones) == Decimal("500.00")


def test_parse_openai_plan_rejects_bad_json():
    try:
        _parse_openai_plan("not json", Decimal("100"))
        raise AssertionError("expected AIPlannerError")
    except AIPlannerError:
        pass


def test_parse_openai_plan_rejects_percentages_not_summing_to_100():
    raw = (
        '{"milestones": ['
        '{"title": "A", "description": "a", "payment_percentage": 50},'
        '{"title": "B", "description": "b", "payment_percentage": 30}'
        '], "estimated_duration_days": 5}'
    )
    try:
        _parse_openai_plan(raw, Decimal("100"))
        raise AssertionError("expected AIPlannerError")
    except AIPlannerError:
        pass


def test_parse_openai_plan_rejects_too_few_milestones():
    raw = (
        '{"milestones": ['
        '{"title": "A", "description": "a", "payment_percentage": 100}'
        '], "estimated_duration_days": 5}'
    )
    try:
        _parse_openai_plan(raw, Decimal("100"))
        raise AssertionError("expected AIPlannerError")
    except AIPlannerError:
        pass

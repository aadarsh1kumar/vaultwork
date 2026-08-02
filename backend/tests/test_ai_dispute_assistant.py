from app.services.ai_dispute_assistant import generate_dispute_summary


def test_fallback_summary_used_without_api_key(monkeypatch):
    monkeypatch.setattr("app.services.ai_dispute_assistant.settings.OPENAI_API_KEY", None)
    summary, ai_generated = generate_dispute_summary(
        requirements="Build a landing page",
        submitted_work="Notes: done. Repo: none. Files: none",
        client_feedback="Not what I asked for",
        dispute_reason="The freelancer didn't deliver the pricing table",
    )
    assert ai_generated is False
    assert "Build a landing page" in summary
    assert "pricing table" in summary
    assert "no OPENAI_API_KEY" in summary


def test_fallback_summary_handles_missing_feedback(monkeypatch):
    monkeypatch.setattr("app.services.ai_dispute_assistant.settings.OPENAI_API_KEY", None)
    summary, ai_generated = generate_dispute_summary(
        requirements="Build an API",
        submitted_work="Notes: done",
        client_feedback="",
        dispute_reason="Missing endpoints",
    )
    assert ai_generated is False
    assert "none recorded" in summary

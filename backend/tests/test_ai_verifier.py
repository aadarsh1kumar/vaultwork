from decimal import Decimal

from app.models.enums import AIRecommendation
from app.services.ai_verifier import AIVerifierError, _parse_openai_verification, analyze_submission


def test_heuristic_full_submission_scores_complete(monkeypatch):
    monkeypatch.setattr("app.services.ai_verifier.settings.OPENAI_API_KEY", None)
    result = analyze_submission(
        milestone_title="Build login page",
        milestone_description="A login page with email/password auth.",
        submission_notes="x" * 150,
        repo_url="https://github.com/example/repo",
        file_names=["screenshot.png"],
    )
    assert result.ai_generated is False
    assert result.progress_score == Decimal("100")
    assert result.recommendation == AIRecommendation.COMPLETE


def test_heuristic_empty_submission_scores_needs_revision(monkeypatch):
    monkeypatch.setattr("app.services.ai_verifier.settings.OPENAI_API_KEY", None)
    result = analyze_submission(
        milestone_title="Build login page",
        milestone_description="A login page with email/password auth.",
        submission_notes="",
        repo_url=None,
        file_names=[],
    )
    assert result.progress_score == Decimal("0")
    assert result.recommendation == AIRecommendation.NEEDS_REVISION


def test_heuristic_partial_submission(monkeypatch):
    monkeypatch.setattr("app.services.ai_verifier.settings.OPENAI_API_KEY", None)
    result = analyze_submission(
        milestone_title="X",
        milestone_description="Y",
        submission_notes="this note is twenty five chars",  # >=20 chars -> +20
        repo_url="https://github.com/example/repo",  # +30
        file_names=[],
    )
    assert result.progress_score == Decimal("50")
    assert result.recommendation == AIRecommendation.PARTIAL


def test_parse_openai_verification_valid():
    raw = '{"progress_score": 85, "recommendation": "complete", "summary": "Looks complete."}'
    result = _parse_openai_verification(raw)
    assert result.ai_generated is True
    assert result.progress_score == Decimal("85")
    assert result.recommendation == AIRecommendation.COMPLETE


def test_parse_openai_verification_rejects_bad_json():
    try:
        _parse_openai_verification("not json")
        raise AssertionError("expected AIVerifierError")
    except AIVerifierError:
        pass


def test_parse_openai_verification_rejects_out_of_range_score():
    raw = '{"progress_score": 150, "recommendation": "complete", "summary": "x"}'
    try:
        _parse_openai_verification(raw)
        raise AssertionError("expected AIVerifierError")
    except AIVerifierError:
        pass


def test_parse_openai_verification_rejects_bad_recommendation():
    raw = '{"progress_score": 50, "recommendation": "maybe", "summary": "x"}'
    try:
        _parse_openai_verification(raw)
        raise AssertionError("expected AIVerifierError")
    except AIVerifierError:
        pass

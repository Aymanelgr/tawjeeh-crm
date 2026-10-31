from types import SimpleNamespace

from app.services.scoring import calculate_lead_score


def test_scoring_is_bounded_and_explainable():
    lead = SimpleNamespace(
        academic_score=17,
        budget=20000,
        french_level="B2",
        english_level="B1",
        motivation="Je souhaite déposer mes candidatures cette année et préparer mon admission rapidement.",
        study_objectives="Master en cybersécurité en France",
        program="Cybersécurité",
        financing_capacity="bonne",
        open_answers={"intent": "Je souhaite être contacté pour commencer"},
        phone="0600000000",
        email="student@example.com",
    )
    score, breakdown, probability = calculate_lead_score(lead)
    assert 0 <= score <= 100
    assert set(breakdown) == {"academic", "budget", "language", "motivation", "compatibility", "intent"}
    assert score == sum(breakdown.values())
    assert probability == round(score / 100, 2)

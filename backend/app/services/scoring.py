from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.services.settings import DEFAULT_SCORING_CONFIG

LANGUAGE_POINTS = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 5, "NATIVE": 5}


def _value(obj: Any, name: str, default: Any = None) -> Any:
    return getattr(obj, name, default)


def _scaled(value: float, old_maximum: int, new_maximum: int) -> int:
    return max(0, min(new_maximum, round((value / old_maximum) * new_maximum)))


def calculate_lead_score(lead: Any, config: dict | None = None) -> tuple[int, dict[str, int], float]:
    config = config or DEFAULT_SCORING_CONFIG
    weights = {**DEFAULT_SCORING_CONFIG["weights"], **(config.get("weights") or {})}

    academic_raw = max(0.0, min(float(_value(lead, "academic_score", 0) or 0), 20.0))
    academic = round((academic_raw / 20.0) * weights["academic"])

    budget_raw = float(Decimal(str(_value(lead, "budget", 0) or 0)))
    threshold_points = 0
    for threshold in config.get("budget_thresholds") or DEFAULT_SCORING_CONFIG["budget_thresholds"]:
        if budget_raw >= float(threshold["minimum"]):
            threshold_points = int(threshold["points"])
            break
    budget = _scaled(threshold_points, 20, weights["budget"])

    french = LANGUAGE_POINTS.get(str(_value(lead, "french_level", "A1")).upper(), 1)
    english = LANGUAGE_POINTS.get(str(_value(lead, "english_level", "A1")).upper(), 1)
    language_base = ((max(french, english) * 0.7 + min(french, english) * 0.3) / 5) * 15
    language = _scaled(language_base, 15, weights["language"])

    motivation_text = f"{_value(lead, 'motivation', '')} {_value(lead, 'study_objectives', '')}".strip()
    motivation_base = min(15, round(len(motivation_text) / 40))
    if any(word in motivation_text.lower() for word in ("urgent", "cette année", "inscription", "visa", "admission")):
        motivation_base = min(15, motivation_base + 3)
    motivation = _scaled(motivation_base, 15, weights["motivation"])

    program = str(_value(lead, "program", "")).strip()
    financing = str(_value(lead, "financing_capacity", "")).lower()
    compatibility_base = 5
    if program:
        compatibility_base += 5
    if financing in {"bonne", "élevée", "high", "good", "oui", "yes", "stable", "élevé"} or budget_raw >= 15000:
        compatibility_base += 5
    elif financing in {"medium", "moyenne", "modérée", "moderate"} or budget_raw >= 7500:
        compatibility_base += 3
    compatibility = _scaled(min(15, compatibility_base), 15, weights["compatibility"])

    answers = _value(lead, "open_answers", {}) or {}
    answer_text = " ".join(str(value) for value in answers.values()).lower()
    intent_base = 3
    intent_terms = ("acheter", "commencer", "rendez-vous", "contact", "rapidement", "inscrire")
    if any(word in answer_text for word in intent_terms):
        intent_base += 4
    if _value(lead, "phone", "") and _value(lead, "email", ""):
        intent_base += 3
    intent = _scaled(min(10, intent_base), 10, weights["intent"])

    breakdown = {
        "academic": academic,
        "budget": budget,
        "language": language,
        "motivation": motivation,
        "compatibility": compatibility,
        "intent": intent,
    }
    maximum = max(1, sum(weights.values()))
    raw_score = sum(breakdown.values())
    score = max(0, min(100, round((raw_score / maximum) * 100)))
    return score, breakdown, round(score / 100.0, 2)

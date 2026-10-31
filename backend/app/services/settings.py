from __future__ import annotations

from copy import deepcopy

from sqlalchemy.orm import Session

from app.models.settings import ApplicationSettings

LEAD_STATUSES = ["Nouveau", "À contacter", "Contacté", "Qualifié", "Opportunité", "Client", "Perdu"]
LANGUAGE_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
FINANCING_OPTIONS = ["Limited", "Medium", "Good", "High"]
PURCHASE_STATUSES = ["pending", "paid", "cancelled", "refunded"]

DEFAULT_SCORING_CONFIG = {
    "version": 1,
    "weights": {
        "academic": 25,
        "budget": 20,
        "language": 15,
        "motivation": 15,
        "compatibility": 15,
        "intent": 10,
    },
    "budget_thresholds": [
        {"minimum": 30000, "points": 20},
        {"minimum": 15000, "points": 16},
        {"minimum": 7500, "points": 12},
        {"minimum": 3000, "points": 8},
        {"minimum": 1, "points": 4},
    ],
}


def get_application_settings(db: Session) -> ApplicationSettings:
    settings = db.get(ApplicationSettings, 1)
    if settings is None:
        settings = ApplicationSettings(id=1, scoring_config=deepcopy(DEFAULT_SCORING_CONFIG))
        db.add(settings)
        db.flush()
    elif not settings.scoring_config:
        settings.scoring_config = deepcopy(DEFAULT_SCORING_CONFIG)
    return settings

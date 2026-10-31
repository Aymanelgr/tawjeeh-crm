from __future__ import annotations

from app.core.database import SessionLocal
from app.models import AssignmentState
from app.services.settings import get_application_settings


def seed() -> None:
    """Create only required singleton rows; business data is configured in the CRM."""
    with SessionLocal() as db:
        if not db.get(AssignmentState, 1):
            db.add(AssignmentState(id=1))
        get_application_settings(db)
        db.commit()
        print("Application baseline is ready")


if __name__ == "__main__":
    seed()

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Agent, AssignmentState


def assign_next_agent(db: Session) -> str | None:
    state = db.execute(select(AssignmentState).where(AssignmentState.id == 1).with_for_update()).scalar_one_or_none()
    if state is None:
        state = AssignmentState(id=1)
        db.add(state)
        db.flush()

    agents = list(db.execute(select(Agent).where(Agent.active.is_(True)).order_by(Agent.username)).scalars())
    if not agents:
        return None

    index = 0
    if state.last_agent_id:
        for current_index, agent in enumerate(agents):
            if agent.id == state.last_agent_id:
                index = (current_index + 1) % len(agents)
                break

    selected = agents[index]
    selected.last_assigned_at = datetime.now(UTC)
    state.last_agent_id = selected.id
    db.flush()
    return selected.username

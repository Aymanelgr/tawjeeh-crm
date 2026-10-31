from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models import Agent
from app.schemas.common import ORMModel
from app.services.keycloak_sync import sync_agents_from_keycloak

router = APIRouter(prefix="/agents", tags=["agents"])


class AgentRead(ORMModel):
    id: str
    username: str
    display_name: str
    active: bool


class AgentUpdate(BaseModel):
    active: bool | None = None
    display_name: str | None = Field(default=None, min_length=2, max_length=160)


@router.get("", response_model=list[AgentRead])
def list_agents(
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "manager")),
):
    return list(db.execute(select(Agent).order_by(Agent.username)).scalars())


@router.post("/sync", response_model=list[AgentRead])
def sync_agents(
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
):
    sync_agents_from_keycloak()
    db.expire_all()
    return list(db.execute(select(Agent).order_by(Agent.username)).scalars())


@router.patch("/{agent_id}", response_model=AgentRead)
def update_agent(
    agent_id: str,
    payload: AgentUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(agent, field, value)
    db.commit()
    db.refresh(agent)
    return agent

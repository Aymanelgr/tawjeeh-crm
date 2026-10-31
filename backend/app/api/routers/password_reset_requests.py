from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models import PasswordResetRequest
from app.schemas.password_reset_request import PasswordResetRequestRead, PasswordResetRequestUpdate

router = APIRouter(prefix="/password-reset-requests", tags=["password-reset-requests"])


@router.get("", response_model=list[PasswordResetRequestRead])
def list_password_reset_requests(
    request_status: str | None = Query(default=None, alias="status"),
    _: CurrentUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = select(PasswordResetRequest)
    if request_status:
        query = query.where(PasswordResetRequest.status == request_status)
    return db.execute(query.order_by(PasswordResetRequest.created_at.desc())).scalars().all()


@router.patch("/{request_id}", response_model=PasswordResetRequestRead)
def resolve_password_reset_request(
    request_id: str,
    payload: PasswordResetRequestUpdate,
    actor: CurrentUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    password_request = db.get(PasswordResetRequest, request_id)
    if not password_request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Password request not found")
    if password_request.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Password request is already resolved")
    password_request.status = payload.status
    password_request.resolved_at = datetime.now(UTC)
    password_request.resolved_by = actor.username
    db.commit()
    db.refresh(password_request)
    return password_request

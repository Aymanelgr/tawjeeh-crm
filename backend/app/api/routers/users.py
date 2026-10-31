from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import CurrentUser, require_roles
from app.schemas.user import (
    PasswordChange,
    PasswordReset,
    RoleRead,
    SelfProfileUpdate,
    UserCreate,
    UserRead,
    UserUpdate,
)
from app.services.keycloak_admin import (
    APPLICATION_ROLES,
    ROLE_DESCRIPTIONS,
    KeycloakAdmin,
    KeycloakAdminError,
    get_keycloak_admin,
)
from app.services.keycloak_sync import sync_agents_from_keycloak

router = APIRouter(prefix="/users", tags=["users"])


def identity_service() -> KeycloakAdmin:
    try:
        return get_keycloak_admin()
    except KeycloakAdminError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def execute(operation):
    try:
        return operation()
    except KeycloakAdminError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/me", response_model=UserRead)
def get_my_profile(
    actor: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
    identity: KeycloakAdmin = Depends(identity_service),
):
    return execute(lambda: identity.get_user(actor.subject))


@router.patch("/me", response_model=UserRead)
def update_my_profile(
    payload: SelfProfileUpdate,
    actor: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
    identity: KeycloakAdmin = Depends(identity_service),
):
    return execute(lambda: identity.update_own_profile(actor.subject, payload))


@router.post("/me/password", response_model=UserRead)
def change_my_password(
    payload: PasswordChange,
    actor: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
    identity: KeycloakAdmin = Depends(identity_service),
):
    return execute(
        lambda: identity.change_own_password(
            actor.subject, actor.username, payload.current_password, payload.new_password
        )
    )


@router.get("/roles", response_model=list[RoleRead])
def list_roles(_: CurrentUser = Depends(require_roles("admin"))):
    return [RoleRead(name=role, description=ROLE_DESCRIPTIONS[role]) for role in APPLICATION_ROLES]


@router.get("", response_model=list[UserRead])
def list_users(
    _: CurrentUser = Depends(require_roles("admin")),
    identity: KeycloakAdmin = Depends(identity_service),
):
    return execute(identity.list_users)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    _: CurrentUser = Depends(require_roles("admin")),
    identity: KeycloakAdmin = Depends(identity_service),
):
    user = execute(lambda: identity.create_user(payload))
    sync_agents_from_keycloak()
    return user


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: str,
    payload: UserUpdate,
    actor: CurrentUser = Depends(require_roles("admin")),
    identity: KeycloakAdmin = Depends(identity_service),
):
    user = execute(lambda: identity.update_user(user_id, payload, actor_subject=actor.subject))
    sync_agents_from_keycloak()
    return user


@router.post("/{user_id}/reset-password", response_model=UserRead)
def reset_user_password(
    user_id: str,
    payload: PasswordReset,
    _: CurrentUser = Depends(require_roles("admin")),
    identity: KeycloakAdmin = Depends(identity_service),
):
    return execute(lambda: identity.reset_password(user_id, payload.temporary_password))

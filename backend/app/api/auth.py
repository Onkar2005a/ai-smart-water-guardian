from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import Principal, get_current_principal, get_db, global_roles
from backend.app.schemas.auth import CurrentUser, LoginRequest, PasswordChange, ProfileUpdate, RegisterRequest, TokenResponse, UserProfile
from backend.app.services.auth import AuthService
from database.models import AuditLog

router = APIRouter(prefix="/auth", tags=["authentication"])


def _cookie(response: Response, request: Request, name: str, value: str, *, max_age: int, httponly: bool) -> None:
    settings = request.app.state.settings
    response.set_cookie(name, value, max_age=max_age, httponly=httponly, secure=settings.cookie_secure,
                        samesite="strict", path="/")


def _set_tokens(response: Response, request: Request, access: str, refresh: str, csrf: str, expires_in: int) -> None:
    settings = request.app.state.settings
    _cookie(response, request, settings.access_cookie_name, access, max_age=expires_in, httponly=True)
    _cookie(response, request, settings.refresh_cookie_name, refresh, max_age=settings.refresh_token_ttl_days * 86400, httponly=True)
    _cookie(response, request, settings.csrf_cookie_name, csrf, max_age=settings.refresh_token_ttl_days * 86400, httponly=False)


def _clear_tokens(response: Response, request: Request) -> None:
    settings = request.app.state.settings
    for name in (settings.access_cookie_name, settings.refresh_cookie_name, settings.csrf_cookie_name):
        response.delete_cookie(name, path="/", secure=settings.cookie_secure, httponly=name != settings.csrf_cookie_name, samesite="strict")


@router.post("/register", response_model=UserProfile, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    user = AuthService(db, request.app.state.settings).register(payload.email, payload.display_name, payload.password)
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    auth = AuthService(db, request.app.state.settings)
    user = auth.authenticate(payload.email, payload.password)
    _, access, refresh, csrf, expires = auth.issue_session(user)
    _set_tokens(response, request, access, refresh, csrf, expires)
    return TokenResponse(access_token=access, expires_in=expires, csrf_token=csrf)


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response, x_csrf_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    settings = request.app.state.settings
    token = request.cookies.get(settings.refresh_cookie_name)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "refresh_token_required")
    user, _, access, refresh_token, csrf, expires = AuthService(db, settings).rotate_refresh(
        token, request.cookies.get(settings.csrf_cookie_name), x_csrf_token
    )
    _set_tokens(response, request, access, refresh_token, csrf, expires)
    return TokenResponse(access_token=access, expires_in=expires, csrf_token=csrf)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, principal: Principal = Depends(get_current_principal),
           x_csrf_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    settings = request.app.state.settings
    csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
    if csrf_cookie and (not x_csrf_token or not secrets.compare_digest(csrf_cookie, x_csrf_token)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "csrf_validation_failed")
    AuthService(db, settings).revoke_session(principal.session_id, principal.user.id)
    _clear_tokens(response, request)


@router.get("/me", response_model=CurrentUser)
def me(request: Request, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    roles = global_roles(db, principal.user.id)
    repository = AuthService(db, request.app.state.settings).repo
    sites = repository.site_ids(principal.user.id)
    return CurrentUser(id=principal.user.id, email=principal.user.email, display_name=principal.user.display_name,
                       is_active=principal.user.is_active, global_roles=sorted(roles), site_ids=sites,
                       site_roles=repository.site_roles(principal.user.id),
                       created_at=principal.user.created_at)


@router.patch("/me", response_model=UserProfile)
def update_me(payload: ProfileUpdate, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    principal.user.display_name = payload.display_name.strip()
    db.add(AuditLog(actor_user_id=principal.user.id, action="user.profile_updated", resource_type="user", resource_id=str(principal.user.id)))
    db.commit()
    db.refresh(principal.user)
    return principal.user


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: PasswordChange, request: Request, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    AuthService(db, request.app.state.settings).change_password(principal.user, payload.current_password, payload.new_password)

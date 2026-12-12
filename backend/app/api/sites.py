from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, true
from sqlalchemy.orm import Session

from backend.app.api.dependencies import Principal, get_current_principal, get_db, global_roles, require_admin, require_site_role
from backend.app.schemas.sites import MembershipCreate, MembershipOut, SiteCreate, SiteOut, SiteUpdate
from database.models import AuditLog, Role, Site, SiteMembership, User

router = APIRouter(prefix="/sites", tags=["sites"])


def ensure_role(db: Session, code: str) -> Role:
    role = db.scalar(select(Role).where(Role.code == code))
    if role is None:
        role = Role(id=uuid4(), code=code, description={"admin": "Global administrator", "operator": "Site operator", "viewer": "Read-only site member"}.get(code))
        db.add(role)
        db.flush()
    return role


@router.get("", response_model=list[SiteOut])
def list_sites(principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    if "admin" in global_roles(db, principal.user.id):
        return list(db.scalars(select(Site).order_by(Site.name)))
    return list(db.scalars(select(Site).join(SiteMembership, SiteMembership.site_id == Site.id)
                           .where(SiteMembership.user_id == principal.user.id, Site.is_active == true()).order_by(Site.name)))


@router.post("", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
def create_site(payload: SiteCreate, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_admin(principal, db)
    site = Site(name=payload.name.strip(), site_type=payload.site_type, timezone_name=payload.timezone_name)
    db.add(site)
    db.flush()
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site.id, action="site.created", resource_type="site", resource_id=str(site.id)))
    db.commit()
    db.refresh(site)
    return site


@router.get("/{site_id}", response_model=SiteOut)
def get_site(site_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    site = db.scalar(select(Site).where(Site.id == site_id))
    if site is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site_not_found")
    return site


@router.patch("/{site_id}", response_model=SiteOut)
def update_site(site_id: UUID, payload: SiteUpdate, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    site = db.scalar(select(Site).where(Site.id == site_id))
    if site is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site_not_found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(site, key, value.strip() if key == "name" and value is not None else value)
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="site.updated", resource_type="site", resource_id=str(site.id)))
    db.commit()
    db.refresh(site)
    return site


@router.get("/{site_id}/memberships", response_model=list[MembershipOut])
def list_memberships(site_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    return list(db.scalars(select(SiteMembership).where(SiteMembership.site_id == site_id).order_by(SiteMembership.granted_at.desc())))


@router.post("/{site_id}/memberships", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
def add_membership(site_id: UUID, payload: MembershipCreate, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_admin(principal, db)
    if db.scalar(select(Site.id).where(Site.id == site_id)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site_not_found")
    user = db.get(User, payload.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user_not_found")
    if db.scalar(select(SiteMembership.id).where(SiteMembership.site_id == site_id, SiteMembership.user_id == payload.user_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "site_membership_exists")
    role = ensure_role(db, payload.role_code)
    membership = SiteMembership(site_id=site_id, user_id=payload.user_id, role_id=role.id)
    db.add(membership)
    db.flush()
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="site_membership.created",
                    resource_type="site_membership", resource_id=str(membership.id)))
    db.commit()
    db.refresh(membership)
    return membership


@router.delete("/{site_id}/memberships/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_membership(site_id: UUID, user_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_admin(principal, db)
    membership = db.scalar(select(SiteMembership).where(SiteMembership.site_id == site_id, SiteMembership.user_id == user_id))
    if membership is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "membership_not_found")
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="site_membership.removed",
                    resource_type="site_membership", resource_id=str(membership.id)))
    db.delete(membership)
    db.commit()

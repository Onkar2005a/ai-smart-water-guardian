from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from uuid import UUID, uuid4

from fastapi import Request, APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    Principal,
    get_current_principal,
    get_db,
    global_roles,
    require_admin,
    require_site_role,
)
from backend.app.schemas.sites import (
    DomesticSiteCreate,
    IndustrialSiteRequestCreate,
    MembershipCreate,
    MembershipOut,
    SiteCreate,
    SiteOut,
    SiteProvisioningDecision,
    SiteProvisioningRequestOut,
    SiteUpdate,
)
from database.models import Device, AuditLog, Role, Site, SiteMembership, SiteProvisioningRequest, User, UserPreference

router = APIRouter(prefix="/sites", tags=["sites"])


def ensure_role(db: Session, code: str) -> Role:
    role = db.scalar(select(Role).where(Role.code == code))
    if role is None:
        role = Role(
            id=uuid4(),
            code=code,
            description={
                "admin": "Global administrator",
                "owner": "Site-scoped site owner",
                "operator": "Site operator",
                "viewer": "Read-only site member",
            }.get(code),
        )
        db.add(role)
        db.flush()
    return role


def _site_owner_role(db: Session) -> Role:
    role = db.scalar(select(Role).where(Role.code == "owner"))
    if role is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "site_owner_role_unavailable")
    return role


def _set_onboarding_state(
    db: Session,
    user_id: UUID,
    *,
    usage_type: str,
    site_name: str,
    timezone_name: str,
    connection_mode: str,
    site_id: UUID | None = None,
    provisioning_status: str | None = None,
) -> None:
    row = db.scalar(
        select(UserPreference).where(
            UserPreference.user_id == user_id,
            UserPreference.preference_key == "onboarding",
        )
    )
    value: dict[str, object] = {}
    if row is not None:
        try:
            previous = json.loads(row.preference_value)
        except (TypeError, ValueError):
            previous = None
        if isinstance(previous, dict):
            value.update(previous)
    value.update(
        {
            "schema_version": 1,
            "completed": True,
            "usage_type": usage_type,
            "connection_mode": connection_mode,
            "site_draft": {"name": site_name, "timezone_name": timezone_name},
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    if site_id is not None:
        value["site_id"] = str(site_id)
    if provisioning_status is not None:
        value["provisioning_status"] = provisioning_status
    encoded = json.dumps(value, separators=(",", ":"), allow_nan=False)
    if row is None:
        db.add(UserPreference(user_id=user_id, preference_key="onboarding", preference_value=encoded))
    else:
        row.preference_value = encoded


def _membership_out(membership: SiteMembership, user: User, role: Role) -> MembershipOut:
    return MembershipOut(
        id=membership.id,
        site_id=membership.site_id,
        user_id=membership.user_id,
        role_id=membership.role_id,
        granted_at=membership.granted_at,
        user_email=user.email,
        display_name=user.display_name,
        role_code=role.code,
    )


def _request_out(row: SiteProvisioningRequest, user: User) -> SiteProvisioningRequestOut:
    return SiteProvisioningRequestOut(
        id=row.id,
        requester_user_id=row.requester_user_id,
        requester_email=user.email,
        requester_display_name=user.display_name,
        site_type="industrial",
        site_name=row.site_name,
        timezone_name=row.timezone_name,
        connection_mode=row.connection_mode,
        status=row.status,
        requested_at=row.requested_at,
        reviewed_at=row.reviewed_at,
        reviewed_by_user_id=row.reviewed_by_user_id,
        review_note=row.review_note,
        approved_site_id=row.approved_site_id,
    )


@router.get("", response_model=list[SiteOut])
def list_sites(principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    if "admin" in global_roles(db, principal.user.id):
        return list(db.scalars(select(Site).where(Site.is_active == true()).order_by(Site.name)))
    return list(
        db.scalars(
            select(Site)
            .join(SiteMembership, SiteMembership.site_id == Site.id)
            .where(SiteMembership.user_id == principal.user.id, Site.is_active == true())
            .order_by(Site.name)
        )
    )


@router.post("", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
def create_site(
    payload: SiteCreate,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    """Administrator provisioning; an optional owner is always site-scoped."""
    require_admin(principal, db)
    owner = None
    if payload.owner_email:
        owner = db.scalar(
            select(User).where(
                User.email_normalized == str(payload.owner_email).strip().casefold(),
                User.is_active.is_(True),
            )
        )
        if owner is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "active_owner_account_not_found")

    site = Site(name=payload.name, site_type=payload.site_type, timezone_name=payload.timezone_name)
    db.add(site)
    db.flush()
    if owner is not None:
        db.add(SiteMembership(site_id=site.id, user_id=owner.id, role_id=_site_owner_role(db).id))
    db.add(
        AuditLog(
            actor_user_id=principal.user.id,
            site_id=site.id,
            action="site.created",
            resource_type="site",
            resource_id=str(site.id),
        )
    )
    db.commit()
    db.refresh(site)
    return site


@router.post("/domestic", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
def create_domestic_site(
    payload: DomesticSiteCreate,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    """Create a domestic site owned only within that new site."""
    owner_role = _site_owner_role(db)
    site = Site(name=payload.name, site_type="domestic", timezone_name=payload.timezone_name)
    db.add(site)
    db.flush()
    db.add(SiteMembership(site_id=site.id, user_id=principal.user.id, role_id=owner_role.id))
    _set_onboarding_state(
        db,
        principal.user.id,
        usage_type="domestic",
        site_name=site.name,
        timezone_name=site.timezone_name,
        connection_mode=payload.connection_mode,
        site_id=site.id,
    )
    db.add(
        AuditLog(
            actor_user_id=principal.user.id,
            site_id=site.id,
            action="site.self_service_created",
            resource_type="site",
            resource_id=str(site.id),
        )
    )
    db.commit()
    db.refresh(site)
    return site


@router.post("/provisioning-requests", response_model=SiteProvisioningRequestOut, status_code=status.HTTP_201_CREATED)
def request_industrial_site(
    payload: IndustrialSiteRequestCreate,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    """Industrial site requests require administrator review before access exists."""
    existing = db.scalar(
        select(SiteProvisioningRequest.id).where(
            SiteProvisioningRequest.requester_user_id == principal.user.id,
            SiteProvisioningRequest.status == "pending",
        )
    )
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "industrial_site_request_pending")
    row = SiteProvisioningRequest(
        requester_user_id=principal.user.id,
        site_type="industrial",
        site_name=payload.name,
        timezone_name=payload.timezone_name,
        connection_mode=payload.connection_mode,
        status="pending",
    )
    db.add(row)
    db.flush()
    _set_onboarding_state(
        db,
        principal.user.id,
        usage_type="industrial",
        site_name=payload.name,
        timezone_name=payload.timezone_name,
        connection_mode=payload.connection_mode,
        provisioning_status="pending",
    )
    db.add(
        AuditLog(
            actor_user_id=principal.user.id,
            site_id=None,
            action="site.provisioning_requested",
            resource_type="site_provisioning_request",
            resource_id=str(row.id),
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "industrial_site_request_pending") from exc
    db.refresh(row)
    return _request_out(row, principal.user)


@router.get("/me/provisioning-requests", response_model=list[SiteProvisioningRequestOut])
def list_my_site_requests(
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(SiteProvisioningRequest, User)
        .join(User, User.id == SiteProvisioningRequest.requester_user_id)
        .where(SiteProvisioningRequest.requester_user_id == principal.user.id)
        .order_by(SiteProvisioningRequest.requested_at.desc())
    ).all()
    return [_request_out(row, user) for row, user in rows]


@router.get("/admin/provisioning-requests", response_model=list[SiteProvisioningRequestOut])
def list_site_requests_for_admin(
    state: str = "pending",
    limit: int = 100,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    require_admin(principal, db)
    if state not in {"pending", "approved", "rejected", "all"} or not 1 <= limit <= 500:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_site_request_filter")
    query = select(SiteProvisioningRequest, User).join(User, User.id == SiteProvisioningRequest.requester_user_id)
    if state != "all":
        query = query.where(SiteProvisioningRequest.status == state)
    rows = db.execute(query.order_by(SiteProvisioningRequest.requested_at.desc()).limit(limit)).all()
    return [_request_out(row, user) for row, user in rows]


@router.post("/admin/provisioning-requests/{request_id}/approve", response_model=SiteProvisioningRequestOut)
def approve_industrial_site_request(
    request_id: UUID,
    payload: SiteProvisioningDecision,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    require_admin(principal, db)
    row = db.scalar(select(SiteProvisioningRequest).where(SiteProvisioningRequest.id == request_id))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site_request_not_found")
    if row.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "site_request_already_reviewed")

    site = Site(name=row.site_name, site_type="industrial", timezone_name=row.timezone_name)
    db.add(site)
    db.flush()
    db.add(SiteMembership(site_id=site.id, user_id=row.requester_user_id, role_id=_site_owner_role(db).id))
    reviewed_at = datetime.now(timezone.utc)
    result = db.execute(
        update(SiteProvisioningRequest)
        .where(SiteProvisioningRequest.id == request_id, SiteProvisioningRequest.status == "pending")
        .values(
            status="approved",
            reviewed_at=reviewed_at,
            reviewed_by_user_id=principal.user.id,
            review_note=payload.review_note,
            approved_site_id=site.id,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "site_request_already_reviewed")
    _set_onboarding_state(
        db,
        row.requester_user_id,
        usage_type="industrial",
        site_name=row.site_name,
        timezone_name=row.timezone_name,
        connection_mode=row.connection_mode,
        site_id=site.id,
        provisioning_status="approved",
    )
    db.add(
        AuditLog(
            actor_user_id=principal.user.id,
            site_id=site.id,
            action="site.provisioning_approved",
            resource_type="site_provisioning_request",
            resource_id=str(request_id),
        )
    )
    db.commit()
    db.refresh(row)
    requester = db.get(User, row.requester_user_id)
    return _request_out(row, requester)


@router.post("/admin/provisioning-requests/{request_id}/reject", response_model=SiteProvisioningRequestOut)
def reject_industrial_site_request(
    request_id: UUID,
    payload: SiteProvisioningDecision,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    require_admin(principal, db)
    row = db.scalar(select(SiteProvisioningRequest).where(SiteProvisioningRequest.id == request_id))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site_request_not_found")
    if row.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "site_request_already_reviewed")
    reviewed_at = datetime.now(timezone.utc)
    result = db.execute(
        update(SiteProvisioningRequest)
        .where(SiteProvisioningRequest.id == request_id, SiteProvisioningRequest.status == "pending")
        .values(
            status="rejected",
            reviewed_at=reviewed_at,
            reviewed_by_user_id=principal.user.id,
            review_note=payload.review_note,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "site_request_already_reviewed")
    db.add(
        AuditLog(
            actor_user_id=principal.user.id,
            site_id=None,
            action="site.provisioning_rejected",
            resource_type="site_provisioning_request",
            resource_id=str(request_id),
        )
    )
    db.commit()
    db.refresh(row)
    requester = db.get(User, row.requester_user_id)
    return _request_out(row, requester)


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
    rows = db.execute(
        select(SiteMembership, User, Role)
        .join(User, User.id == SiteMembership.user_id)
        .join(Role, Role.id == SiteMembership.role_id)
        .where(SiteMembership.site_id == site_id)
        .order_by(SiteMembership.granted_at.desc())
    ).all()
    return [_membership_out(membership, user, role) for membership, user, role in rows]


@router.post("/{site_id}/memberships", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
def add_membership(site_id: UUID, payload: MembershipCreate, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    actor_role = require_site_role(db, principal, site_id, {"owner"})
    if actor_role not in {"admin", "owner"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "site_owner_required")
    if db.scalar(select(Site.id).where(Site.id == site_id)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site_not_found")
    user_query = select(User).where(User.is_active.is_(True))
    if payload.user_id is not None:
        user_query = user_query.where(User.id == payload.user_id)
    else:
        user_query = user_query.where(User.email_normalized == str(payload.user_email).casefold())
    user = db.scalar(user_query)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "active_user_not_found")
    if db.scalar(select(SiteMembership.id).where(SiteMembership.site_id == site_id, SiteMembership.user_id == user.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "site_membership_exists")
    role = ensure_role(db, payload.role_code)
    membership = SiteMembership(site_id=site_id, user_id=user.id, role_id=role.id)
    db.add(membership)
    db.flush()
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="site_membership.created",
                    resource_type="site_membership", resource_id=str(membership.id)))
    db.commit()
    db.refresh(membership)
    return _membership_out(membership, user, role)


@router.delete("/{site_id}/memberships/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_membership(site_id: UUID, user_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    actor_role = require_site_role(db, principal, site_id, {"owner"})
    membership = db.scalar(select(SiteMembership).where(SiteMembership.site_id == site_id, SiteMembership.user_id == user_id))
    if membership is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "membership_not_found")
    member_role = db.get(Role, membership.role_id)
    if member_role is not None and member_role.code == "owner" and actor_role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "site_owner_membership_requires_admin")
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="site_membership.removed",
                    resource_type="site_membership", resource_id=str(membership.id)))
    db.delete(membership)
    db.commit()


@router.get("/{site_id}/connectivity")
def connectivity(site_id: UUID, request: Request, principal: Principal = Depends(get_current_principal),
                 db: Session = Depends(get_db)):
    """Report availability using the same heartbeat window as the dashboard."""
    require_site_role(db, principal, site_id, {"viewer", "operator"})
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=request.app.state.settings.online_window_seconds)
    online = db.scalars(select(Device.id).where(
        Device.site_id == site_id, Device.status == "active",
        Device.last_seen_at >= cutoff, Device.last_seen_at <= now,
    )).all()
    return {"as_of": now, "online": online}

from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.api.dependencies import Principal, require_site_role
from backend.app.schemas.sites import MembershipCreate, IndustrialSiteRequestCreate
from database.models import User


class ScopedMembershipDB:
    def __init__(self, site_id: UUID):
        self.site_id = site_id

    def scalars(self, _statement):
        return iter(())

    def scalar(self, statement):
        params = statement.compile().params
        return "owner" if self.site_id in params.values() else None


def test_site_owner_is_operator_scoped_without_global_role() -> None:
    user = User(
        id=uuid4(),
        email="owner@example.com",
        email_normalized="owner@example.com",
        password_hash="$argon2id$test-only",
        display_name="Site owner",
    )
    site_id = uuid4()
    db = ScopedMembershipDB(site_id)

    assert require_site_role(db, Principal(user=user, session_id=uuid4()), site_id, {"operator"}) == "owner"
    with pytest.raises(HTTPException) as denied:
        require_site_role(db, Principal(user=user, session_id=uuid4()), uuid4(), {"operator"})
    assert denied.value.status_code == 404


def test_membership_cannot_assign_owner_or_admin_or_omit_user() -> None:
    with pytest.raises(ValidationError):
        MembershipCreate(role_code="owner", user_email="operator@example.com")
    with pytest.raises(ValidationError):
        MembershipCreate(role_code="admin", user_email="operator@example.com")
    with pytest.raises(ValidationError):
        MembershipCreate(role_code="viewer")
    with pytest.raises(ValidationError):
        MembershipCreate(role_code="viewer", user_id=uuid4(), user_email="operator@example.com")


def test_industrial_request_requires_valid_site_draft_and_connection_mode() -> None:
    request = IndustrialSiteRequestCreate(
        name="North process building",
        timezone_name="Asia/Kolkata",
        connection_mode="hardware",
        site_type="domestic",
    )
    assert request.name == "North process building"
    assert "site_type" not in request.model_dump()
    with pytest.raises(ValidationError):
        IndustrialSiteRequestCreate(name="", connection_mode="simulation")

from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import models as m


def rejected(db, action):
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            action()
            db.flush()


def add(db, obj):
    db.add(obj)
    db.flush()
    return obj


def draft_version(db):
    user = add(db, m.User(email=f"{uuid4()}@x.dz", password_hash="x", full_name="U",
                          role="MANAGER", department="IT"))
    req = add(db, m.RecruitmentRequest(requester_id=user.id, department="IT", title="t",
                                       reason="CREATION", locations=["Alger"], headcount=1,
                                       missions="m", must_have_skills=["a"]))
    offer = add(db, m.JobOffer(request_id=req.id, recruiter_id=user.id))
    version = add(db, m.JobOfferVersion(offer_id=offer.id, version_number="v1.0", title="t", description="d",
                                        locations=["Alger"], qualifications="q", conditions="c",
                                        created_by=user.id))
    return offer, version


def test_models_match_migration(alembic_cfg):
    command.check(alembic_cfg)


def test_frozen_version_is_immutable(db):
    offer, version = draft_version(db)
    offer.current_version_id = version.id
    version.is_frozen = True
    db.flush()
    rejected(db, lambda: setattr(version, "title", "changed"))


def test_audit_log_is_append_only_and_tokens_single_use(db):
    def entry():
        return m.AuditLog(actor_role="SYSTEM", action="AI_SCHEDULING_COMMIT", entity_type="x",
                          entity_id=uuid4(), meta={"confirmation_jti": "abc"})
    add(db, entry())
    rejected(db, lambda: db.add(entry()))
    for sql in ("UPDATE audit_logs SET action='y'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"):
        rejected(db, lambda: db.execute(text(sql)))


def test_search_channel_array_round_trip(db):
    offer, _ = draft_version(db)
    offer.strategy_channels = ["INTERNAL", "AGENCY"]
    db.flush()
    db.refresh(offer)
    assert [c.value for c in offer.strategy_channels] == ["INTERNAL", "AGENCY"]

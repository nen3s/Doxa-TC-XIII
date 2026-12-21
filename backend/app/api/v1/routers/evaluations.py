"""Endpoints 31-36: Availability slots, evaluations, ranking & final decisions."""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import (
    ApplicationStatus,
    EvaluationStatus,
    FinalOutcome,
    FinalVote,
    InterviewStatus,
    ManagerStance,
    OfferStatus,
    Recommendation,
    Role,
)
from app.core.errors import AppError, ErrorCode
from app.core.security import create_magic_token, get_current_user, require_roles
from app.db.session import get_session
from app.models.tables import (
    Application,
    Candidate,
    Evaluation,
    EvaluationCriterion,
    EvaluationScore,
    Interview,
    JobOffer,
    RecruitmentRequest,
    User,
)
from app.schemas import application as ap
from app.schemas import decision as de
from app.schemas import interview as iv_s
from app.services.audit import write_audit_log
from app.services.notifications import create_notification, send_candidate_email
from app.services.rbac import assert_application_read_access, assert_offer_read_access
from app.services.scheduling import compute_free_slots

router = APIRouter()


@router.get("/availability/slots", response_model=list[iv_s.FreeSlot], tags=["availability"])
async def get_availability_slots(
    evaluator_ids: str = Query(..., description="Comma-separated evaluator UUIDs"),
    date_from: datetime = Query(...),
    date_to: datetime = Query(...),
    duration_min: int = Query(60, ge=15, le=480),
    _: User = Depends(require_roles(Role.INTERNAL_EVALUATOR, Role.RECRUITER, Role.DRH, Role.ADMIN)),
    db: AsyncSession = Depends(get_session),
):
    try:
        ids = [UUID(x.strip()) for x in evaluator_ids.split(",") if x.strip()]
    except ValueError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid evaluator_ids UUID list") from exc
    if not ids:
        raise AppError(ErrorCode.VALIDATION_ERROR, "At least one evaluator_id is required")
    return await compute_free_slots(db, ids, date_from, date_to, duration_min=duration_min)


@router.put("/interviews/{id}/evaluation", response_model=de.EvaluationOut, tags=["evaluations"])
async def upsert_evaluation(
    id: UUID,
    payload: de.EvaluationPutIn,
    user: User = Depends(require_roles(Role.OPERATIONAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    iv = await db.scalar(select(Interview).where(Interview.id == id))
    if not iv:
        raise AppError(ErrorCode.NOT_FOUND)
    app = await db.scalar(select(Application).where(Application.id == iv.application_id))
    if not app or app.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == app.offer_id))
    if not offer or offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED_ACCESS_REVOKED)

    ev = await db.scalar(
        select(Evaluation).where(Evaluation.interview_id == iv.id, Evaluation.evaluator_id == user.id)
    )
    if not ev:
        raise AppError(ErrorCode.FORBIDDEN, "You are not assigned to this interview")

    criteria = (await db.scalars(select(EvaluationCriterion).where(EvaluationCriterion.offer_id == offer.id))).all()
    crit_map = {c.id: c for c in criteria}

    for sc in payload.scores:
        crit = crit_map.get(sc.criterion_id)
        if not crit:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Unknown criterion {sc.criterion_id}")
        if sc.score < 0 or sc.score > crit.max_score:
            raise AppError(ErrorCode.SCORE_OUT_OF_RANGE, f"Score for '{crit.label}' must be 0..{crit.max_score}")

    if payload.submit and get_settings().strict_full_grid:
        submitted_ids = {sc.criterion_id for sc in payload.scores}
        if submitted_ids != set(crit_map.keys()):
            raise AppError(ErrorCode.INCOMPLETE_GRID)

    await db.execute(delete(EvaluationScore).where(EvaluationScore.evaluation_id == ev.id))
    for sc in payload.scores:
        db.add(EvaluationScore(
            evaluation_id=ev.id,
            criterion_id=sc.criterion_id,
            score=sc.score,
            comment=sc.comment,
        ))

    ev.overall_comment = payload.overall_comment
    ev.recommendation = payload.recommendation
    if payload.submit:
        now = datetime.now(UTC)
        ev.status = EvaluationStatus.SUBMITTED
        ev.submitted_at = now
        iv.status = InterviewStatus.COMPLETED
        app.status = ApplicationStatus.EVALUATED
        app.evaluated_at = now
        app.retention_expires_at = now + timedelta(days=get_settings().retention_days)
    else:
        ev.status = EvaluationStatus.DRAFT

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="EVALUATION_SUBMITTED" if payload.submit else "EVALUATION_DRAFT_SAVED",
        entity_type="evaluation",
        entity_id=ev.id,
        offer_id=offer.id,
        application_id=app.id,
    )
    await db.commit()
    await db.refresh(ev)

    scores = (await db.scalars(select(EvaluationScore).where(EvaluationScore.evaluation_id == ev.id))).all()
    return de.EvaluationOut(
        id=ev.id,
        interview_id=ev.interview_id,
        evaluator_id=ev.evaluator_id,
        offer_version_id=ev.offer_version_id,
        assigned_skills=ev.assigned_skills,
        status=ev.status,
        ai_suggested_questions=[iv_s.SuggestedQuestion.model_validate(q) for q in (ev.ai_suggested_questions or [])],
        overall_comment=ev.overall_comment,
        recommendation=ev.recommendation,
        submitted_at=ev.submitted_at,
        scores=[de.ScoreOut.model_validate(s) for s in scores],
    )


@router.get("/applications/{id}/evaluations", response_model=list[de.EvaluationOut], tags=["evaluations"])
async def list_application_evaluations(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    app = await db.scalar(select(Application).where(Application.id == id))
    if not app:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_application_read_access(db, user, app)

    stmt = (
        select(Evaluation)
        .join(Interview, Interview.id == Evaluation.interview_id)
        .where(Interview.application_id == app.id)
    )
    if user.role == Role.OPERATIONAL_EVALUATOR:
        stmt = stmt.where(Evaluation.evaluator_id == user.id)
    evals = (await db.scalars(stmt)).all()

    out = []
    for ev in evals:
        scores = (await db.scalars(select(EvaluationScore).where(EvaluationScore.evaluation_id == ev.id))).all()
        out.append(de.EvaluationOut(
            id=ev.id,
            interview_id=ev.interview_id,
            evaluator_id=ev.evaluator_id,
            offer_version_id=ev.offer_version_id,
            assigned_skills=ev.assigned_skills,
            status=ev.status,
            ai_suggested_questions=[iv_s.SuggestedQuestion.model_validate(q) for q in (ev.ai_suggested_questions or [])],
            overall_comment=ev.overall_comment,
            recommendation=ev.recommendation,
            submitted_at=ev.submitted_at,
            scores=[de.ScoreOut.model_validate(s) for s in scores],
        ))
    return out


@router.get("/offers/{id}/ranking", response_model=de.RankingOut, tags=["evaluations"])
async def get_offer_ranking(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_offer_read_access(db, user, offer)

    criteria = (await db.scalars(select(EvaluationCriterion).where(EvaluationCriterion.offer_id == offer.id))).all()
    crit_map = {c.id: c for c in criteria}

    app_rows = (
        await db.execute(
            select(Application, Candidate)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .where(Application.offer_id == offer.id, Application.is_purged.is_(False))
        )
    ).all()

    threshold = get_settings().divergence_threshold
    ranked: list[de.RankedCandidate] = []

    for app, cand in app_rows:
        eval_rows = (
            await db.execute(
                select(Evaluation, User)
                .join(Interview, Interview.id == Evaluation.interview_id)
                .join(User, User.id == Evaluation.evaluator_id)
                .where(Interview.application_id == app.id, Evaluation.status == EvaluationStatus.SUBMITTED)
            )
        ).all()
        if not eval_rows:
            continue

        eval_scores_list: list[float] = []
        ranked_evals: list[de.RankedEvaluation] = []
        recs: list[Recommendation] = []
        for ev, evaluator in eval_rows:
            scores = (await db.scalars(select(EvaluationScore).where(EvaluationScore.evaluation_id == ev.id))).all()
            weighted = 0.0
            for sc in scores:
                crit = crit_map.get(sc.criterion_id)
                if crit and crit.max_score > 0:
                    weighted += (float(sc.score) / crit.max_score) * crit.weight
            normalized_20 = round((weighted / 100.0) * 20.0, 2)
            eval_scores_list.append(normalized_20)
            if ev.recommendation:
                recs.append(ev.recommendation)
            ranked_evals.append(de.RankedEvaluation(
                evaluator_name=evaluator.full_name,
                score=normalized_20,
                recommendation=ev.recommendation or Recommendation.MAYBE,
                overall_comment=ev.overall_comment or "",
            ))

        official_score = round(sum(eval_scores_list) / len(eval_scores_list), 2)
        spread = round(max(eval_scores_list) - min(eval_scores_list), 2)
        divergence_reasons: list[str] = []
        if spread >= threshold:
            divergence_reasons.append(f"Score spread {spread}/20 >= threshold {threshold}/20")
        has_yes = any(r in (Recommendation.STRONG_YES, Recommendation.YES) for r in recs)
        has_no = any(r == Recommendation.NO for r in recs)
        if has_yes and has_no:
            divergence_reasons.append("Evaluators disagree between YES/STRONG_YES and NO")
        if has_yes and app.manager_stance == ManagerStance.UNFAVORABLE:
            divergence_reasons.append("Evaluator positive recommendation conflicts with Manager UNFAVORABLE stance")

        ranked.append(de.RankedCandidate(
            application_id=app.id,
            candidate_name=cand.full_name,
            status=app.status,
            official_score=official_score,
            score_spread=spread,
            has_divergence=bool(divergence_reasons),
            divergence_reasons=divergence_reasons,
            evaluations=ranked_evals,
            manager_vote=app.manager_vote,
            drh_vote=app.drh_vote,
        ))

    ranked.sort(key=lambda r: r.official_score, reverse=True)
    return de.RankingOut(offer_id=offer.id, candidates=ranked)


@router.post("/applications/{id}/transmit-to-drh", response_model=ap.ApplicationOut, tags=["decision"])
async def transmit_to_drh(
    id: UUID,
    user: User = Depends(require_roles(Role.RECRUITER)),
    db: AsyncSession = Depends(get_session),
):
    row = (
        await db.execute(
            select(Application, Candidate, JobOffer)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .join(JobOffer, JobOffer.id == Application.offer_id)
            .where(Application.id == id)
        )
    ).first()
    if not row:
        raise AppError(ErrorCode.NOT_FOUND)
    app, cand, offer = row
    if app.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    if offer.recruiter_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)

    app.transmitted_at = datetime.now(UTC)
    drh_users = (await db.scalars(select(User).where(User.role == Role.DRH, User.is_active.is_(True)))).all()
    for drh in drh_users:
        await create_notification(
            db,
            user_id=drh.id,
            type="APPLICATION_TRANSMITTED",
            title="Application transmitted for final decision",
            body=f"{cand.full_name} is ready for DRH & Manager final decision.",
            entity_type="application",
            entity_id=app.id,
        )
    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="APPLICATION_TRANSMITTED_TO_DRH",
        entity_type="application",
        entity_id=app.id,
        offer_id=offer.id,
        application_id=app.id,
    )
    await db.commit()
    await db.refresh(app)
    return ap.ApplicationOut(
        id=app.id,
        offer_id=app.offer_id,
        candidate=ap.CandidateOut.model_validate(cand),
        status=app.status,
        created_at=app.created_at,
        evaluated_at=app.evaluated_at,
        retention_expires_at=app.retention_expires_at,
        transmitted_at=app.transmitted_at,
        final_outcome=app.final_outcome.value if app.final_outcome else None,
    )


@router.post("/applications/{id}/final-decision/vote", response_model=de.FinalDecisionOut, tags=["decision"])
async def vote_final_decision(
    id: UUID,
    payload: de.VoteIn,
    user: User = Depends(require_roles(Role.DRH, Role.MANAGER)),
    db: AsyncSession = Depends(get_session),
):
    row = (
        await db.execute(
            select(Application, Candidate, JobOffer, RecruitmentRequest)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .join(JobOffer, JobOffer.id == Application.offer_id)
            .join(RecruitmentRequest, RecruitmentRequest.id == JobOffer.request_id)
            .where(Application.id == id)
        )
    ).first()
    if not row:
        raise AppError(ErrorCode.NOT_FOUND)
    app, cand, offer, req = row
    if app.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    if user.role == Role.MANAGER and user.department and req.department != user.department:
        raise AppError(ErrorCode.FORBIDDEN)

    now = datetime.now(UTC)
    if payload.vote == "REQUEST_COMPLEMENT":
        app.status = ApplicationStatus.COMPLEMENT_REQUESTED
        app.drh_vote = FinalVote.PENDING
        app.manager_vote = FinalVote.PENDING
        app.final_outcome = FinalOutcome.COMPLEMENT
        if user.role == Role.DRH:
            app.drh_comment = payload.comment
            app.drh_voted_at = now
        else:
            app.manager_comment = payload.comment
            app.manager_voted_at = now
        await create_notification(
            db,
            user_id=offer.recruiter_id,
            type="COMPLEMENT_REQUESTED",
            title="Complement requested",
            body=f"Complement requested for {cand.full_name}: {payload.comment}",
            entity_type="application",
            entity_id=app.id,
        )
    else:
        vote_enum = FinalVote(payload.vote)
        if user.role == Role.DRH:
            app.drh_vote = vote_enum
            app.drh_comment = payload.comment
            app.drh_voted_at = now
        else:
            app.manager_vote = vote_enum
            app.manager_comment = payload.comment
            app.manager_voted_at = now

        if app.drh_vote == FinalVote.APPROVE and app.manager_vote == FinalVote.APPROVE:
            app.final_outcome = FinalOutcome.SELECTED
            app.status = ApplicationStatus.FINAL_SELECTED
            app.decision_recorded_by = user.id
            app.decision_recorded_at = now
            app.retention_expires_at = now + timedelta(days=get_settings().retention_days)
        elif app.drh_vote == FinalVote.REJECT and app.manager_vote == FinalVote.REJECT:
            app.final_outcome = FinalOutcome.NOT_SELECTED
            app.status = ApplicationStatus.FINAL_NOT_SELECTED
            app.decision_recorded_by = user.id
            app.decision_recorded_at = now
            app.retention_expires_at = now + timedelta(days=get_settings().retention_days)

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action=f"FINAL_VOTE_{payload.vote}",
        entity_type="application",
        entity_id=app.id,
        offer_id=offer.id,
        application_id=app.id,
        reason=payload.comment,
        meta={"final_outcome": app.final_outcome.value},
    )
    await db.commit()
    await db.refresh(app)

    if app.final_outcome in (FinalOutcome.SELECTED, FinalOutcome.NOT_SELECTED):
        magic_url = f"{get_settings().frontend_url}/candidate/magic/{create_magic_token(cand.id, app.id)}"
        send_candidate_email(
            cand.email,
            "Doxa — Final Recruitment Decision",
            f"Hello {cand.full_name},\n\nA final decision has been recorded for your application: "
            f"{app.final_outcome.value}.\nView details: {magic_url}\n",
        )

    return de.FinalDecisionOut(
        application_id=app.id,
        drh_vote=app.drh_vote,
        drh_comment=app.drh_comment,
        drh_voted_at=app.drh_voted_at,
        manager_vote=app.manager_vote,
        manager_comment=app.manager_comment,
        manager_voted_at=app.manager_voted_at,
        final_outcome=app.final_outcome,
        decision_recorded_by=app.decision_recorded_by,
        decision_recorded_at=app.decision_recorded_at,
    )

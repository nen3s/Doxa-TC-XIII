"""Deterministic availability calculation with Calendly intersection & Doxa fallback."""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import InterviewStatus
from app.core.errors import AppError
from app.models.tables import AvailabilitySlot, Evaluation, Interview
from app.schemas.interview import FreeSlot
from app.services.calendly import fetch_available_times, get_connected_integration, list_event_types


def _overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start < b_end and a_end > b_start


async def compute_free_slots(
    db: AsyncSession,
    evaluator_ids: list[UUID],
    date_from: datetime,
    date_to: datetime,
    duration_min: int = 60,
    limit: int = 10,
) -> list[FreeSlot]:
    if date_to <= date_from:
        return []
    step = timedelta(minutes=duration_min)

    # Load Doxa unavailability & confirmed/proposed interviews for all evaluators
    unavail = (
        await db.scalars(
            select(AvailabilitySlot).where(
                AvailabilitySlot.user_id.in_(evaluator_ids),
                AvailabilitySlot.is_available.is_(False),
                and_(AvailabilitySlot.start_at < date_to, AvailabilitySlot.end_at > date_from),
            )
        )
    ).all()
    busy_interviews = (
        await db.scalars(
            select(Interview)
            .join(Evaluation, Evaluation.interview_id == Interview.id)
            .where(
                Evaluation.evaluator_id.in_(evaluator_ids),
                Interview.status.in_([InterviewStatus.CONFIRMED, InterviewStatus.PROPOSED]),
                Interview.start_at.is_not(None),
                and_(Interview.start_at < date_to, Interview.end_at > date_from),
            )
        )
    ).all()
    blocked: list[tuple[datetime, datetime]] = [
        (u.start_at, u.end_at) for u in unavail
    ] + [
        (iv.start_at, iv.end_at) for iv in busy_interviews if iv.start_at and iv.end_at
    ]

    # Try Calendly intersection if all/any evaluators have Calendly connected
    calendly_windows: list[set[tuple[datetime, datetime]]] = []
    used_calendly = False
    for eid in evaluator_ids:
        integ = await get_connected_integration(db, eid)
        if not integ:
            continue
        try:
            event_types = await list_event_types(db, integ)
            active_et = next((et for et in event_types if et.get("active")), None)
            if not active_et:
                continue
            raw_slots = await fetch_available_times(db, integ, active_et["uri"], date_from, date_to)
            ev_set: set[tuple[datetime, datetime]] = set()
            for item in raw_slots:
                st = datetime.fromisoformat(item["start_time"].replace("Z", "+00:00"))
                en = st + step
                if en <= date_to and not any(_overlaps(st, en, b0, b1) for b0, b1 in blocked):
                    ev_set.add((st, en))
            calendly_windows.append(ev_set)
            used_calendly = True
        except AppError:
            # Fall back to Doxa-native availability if Calendly is temporarily unavailable
            pass

    if used_calendly and calendly_windows:
        common = set.intersection(*calendly_windows)
        return [
            FreeSlot(start_at=s, end_at=e, source="CALENDLY")
            for s, e in sorted(common)[:limit]
        ]

    # Doxa-native fallback: use explicit is_available=True slots if any, else 09:00-17:00 UTC weekdays
    explicit_avail = (
        await db.scalars(
            select(AvailabilitySlot).where(
                AvailabilitySlot.user_id.in_(evaluator_ids),
                AvailabilitySlot.is_available.is_(True),
                and_(AvailabilitySlot.start_at < date_to, AvailabilitySlot.end_at > date_from),
            )
        )
    ).all()

    candidates: list[tuple[datetime, datetime]] = []
    if explicit_avail:
        for slot in explicit_avail:
            cur = max(slot.start_at, date_from)
            end_bound = min(slot.end_at, date_to)
            while cur + step <= end_bound:
                candidates.append((cur, cur + step))
                cur += step
    else:
        cur_day = date_from.astimezone(UTC).replace(hour=9, minute=0, second=0, microsecond=0)
        while cur_day < date_to:
            if cur_day.weekday() < 5:
                day_end = cur_day.replace(hour=17, minute=0)
                cur = max(cur_day, date_from)
                while cur + step <= min(day_end, date_to):
                    candidates.append((cur, cur + step))
                    cur += step
            cur_day += timedelta(days=1)

    results: list[FreeSlot] = []
    for st, en in sorted(set(candidates)):
        if not any(_overlaps(st, en, b0, b1) for b0, b1 in blocked):
            results.append(FreeSlot(start_at=st, end_at=en, source="DOXA"))
            if len(results) >= limit:
                break
    return results

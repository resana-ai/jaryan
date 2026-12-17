"""What came of the person's own applications: counts of their own cards, and nothing about anybody else."""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from jaryan_common.models import JobSource, TrackerActivity, TrackerItem
from pydantic import BaseModel
from sqlalchemy import select

from app.core.deps import Db, TrackerReader
from app.services import people

router = APIRouter(prefix="/me/tracker-report", tags=["Tracker"])
ROWS = 12
CARDS = 5000  # the newest; years of applications for one person


class Row(BaseModel):
    name: str | None  # null: not written on the card. For weeks the Saturday it began, as an ISO date.
    applied: int
    replied: int
    interviews: int
    offers: int


class Report(BaseModel):
    total: Row
    by_source: list[Row]
    by_resume: list[Row]
    by_week: list[Row]
    groups: dict[str, int]  # how many rows each table has in all; ``rows`` of them are here


type Outcome = tuple[TrackerItem, set[str]]


def _row(name: str | None, group: list[Outcome]) -> Row:
    def reached(*stages: str) -> int:
        return sum(1 for _, seen in group if seen & set(stages))

    return Row(
        name=name,
        applied=len(group),
        replied=reached("interview", "offer", "rejected"),  # a refusal is an answer too
        interviews=reached("interview"),
        offers=reached("offer"),
    )


def _by(sent: list[Outcome], name_of: Callable[[TrackerItem], str | None]) -> list[Row]:
    groups: dict[str | None, list[Outcome]] = {}
    for item in sent:
        groups.setdefault(name_of(item[0]), []).append(item)
    rows = [_row(name, group) for name, group in groups.items()]
    return sorted(rows, key=lambda row: (-row.applied, row.name is None, row.name or ""))


def week_of(day: date) -> str:
    """The Saturday that began the week."""
    return (day - timedelta(days=(day.weekday() - 5) % 7)).isoformat()


@router.get("", response_model=Report)
async def report(
    db: Db,
    principal: TrackerReader,
    rows: Annotated[
        int, Query(ge=1, le=500, description="How many rows of each table, most applications first")
    ] = ROWS,
) -> Report:
    """Archived cards count as well: what was tried does not disappear."""
    user = await people.local_user(db, principal)
    newest = select(TrackerItem).where(TrackerItem.user_id == user.id).order_by(TrackerItem.created_at.desc())
    cards = list((await db.execute(newest.limit(CARDS))).scalars())
    seen: dict[object, set[str]] = {card.id: {card.stage} for card in cards}
    moves = select(TrackerActivity.tracker_item_id, TrackerActivity.to_stage).where(
        TrackerActivity.user_id == user.id, TrackerActivity.to_stage.is_not(None)
    )
    for card_id, stage in await db.execute(moves):
        if card_id in seen:
            seen[card_id].add(stage)
    sent = [
        (card, seen[card.id])
        for card in cards
        if card.applied_at or seen[card.id] & {"applied", "interview", "offer", "rejected"}
    ]
    names = select(JobSource.canonical_job_id, JobSource.source_name).where(
        JobSource.canonical_job_id.in_([card.job_id for card, _ in sent if card.job_id])
    )
    sources: dict[object, str] = {}
    for job_id, name in await db.execute(names.order_by(JobSource.is_canonical, JobSource.source_name)):
        sources[job_id] = name  # the canonical source comes last and stays
    sites = _by(sent, lambda card: sources.get(card.job_id))
    resumes = _by(sent, lambda card: card.resume_version)
    weeks = _by(sent, lambda card: week_of(card.applied_at or card.created_at.date()))
    return Report(
        total=_row(None, sent),
        by_source=sites[:rows],
        by_resume=resumes[:rows],
        by_week=sorted(weeks[:rows], key=lambda row: row.name or "", reverse=True),
        groups={"by_source": len(sites), "by_resume": len(resumes), "by_week": len(weeks)},
    )

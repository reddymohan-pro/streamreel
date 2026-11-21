from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..deps import get_current_user, get_owned_profile
from ..models import Content, User, WatchHistory, utcnow
from ..schemas import HistoryItemOut, ProgressIn, ProgressOut

router = APIRouter(prefix="/api/history", tags=["watch history"])

COMPLETED_THRESHOLD = 0.95  # watched >=95% counts as finished
MIN_RESUME_SECONDS = 3  # ignore accidental plays shorter than this for "Continue Watching"


def _percent(progress: float, duration: float) -> float:
    if not duration:
        return 0.0
    return round(min(100.0, progress / duration * 100), 1)


def _duration(row: WatchHistory) -> float:
    return row.duration_seconds or float(row.content.duration_seconds or 0)


def _to_item(row: WatchHistory) -> HistoryItemOut:
    duration = _duration(row)
    return HistoryItemOut(
        content=row.content,
        progress_seconds=row.progress_seconds,
        duration_seconds=duration,
        percent=_percent(row.progress_seconds, duration),
        completed=row.completed,
        last_watched_at=row.last_watched_at,
    )


@router.post("/progress", response_model=ProgressOut)
def save_progress(
    payload: ProgressIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Upsert how far a profile has watched a title. Called periodically by the player."""
    get_owned_profile(payload.profile_id, user, db)
    content = db.get(Content, payload.content_id)
    if content is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Title not found")

    duration = payload.duration_seconds or float(content.duration_seconds or 0)
    progress = min(payload.progress_seconds, duration) if duration else payload.progress_seconds
    completed = bool(duration) and progress >= COMPLETED_THRESHOLD * duration

    def apply(row: WatchHistory) -> None:
        row.progress_seconds = progress
        row.duration_seconds = duration
        row.completed = completed
        row.last_watched_at = utcnow()

    def find() -> WatchHistory | None:
        return db.scalar(
            select(WatchHistory).where(
                WatchHistory.profile_id == payload.profile_id,
                WatchHistory.content_id == payload.content_id,
            )
        )

    row = find()
    if row is None:
        row = WatchHistory(profile_id=payload.profile_id, content_id=payload.content_id)
        apply(row)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            # Two saves raced to insert the first row; update the winner instead.
            db.rollback()
            row = find()
            apply(row)
            db.commit()
    else:
        apply(row)
        db.commit()

    return ProgressOut(
        content_id=payload.content_id,
        progress_seconds=progress,
        duration_seconds=duration,
        percent=_percent(progress, duration),
        completed=completed,
    )


@router.get("/progress/{content_id}", response_model=ProgressOut)
def get_progress(
    content_id: int,
    profile_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Where should playback resume for this profile? (zeros if never watched)"""
    get_owned_profile(profile_id, user, db)
    row = db.scalar(
        select(WatchHistory)
        .options(joinedload(WatchHistory.content))
        .where(WatchHistory.profile_id == profile_id, WatchHistory.content_id == content_id)
    )
    if row is None:
        return ProgressOut(
            content_id=content_id, progress_seconds=0, duration_seconds=0, percent=0, completed=False
        )
    duration = _duration(row)
    return ProgressOut(
        content_id=content_id,
        progress_seconds=row.progress_seconds,
        duration_seconds=duration,
        percent=_percent(row.progress_seconds, duration),
        completed=row.completed,
    )


@router.get("/continue-watching", response_model=List[HistoryItemOut])
def continue_watching(
    profile_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_profile(profile_id, user, db)
    rows = db.scalars(
        select(WatchHistory)
        .options(joinedload(WatchHistory.content))
        .where(
            WatchHistory.profile_id == profile_id,
            WatchHistory.completed.is_(False),
            WatchHistory.progress_seconds >= MIN_RESUME_SECONDS,
        )
        .order_by(WatchHistory.last_watched_at.desc())
        .limit(20)
    ).all()
    return [_to_item(r) for r in rows]


@router.get("", response_model=List[HistoryItemOut])
def watch_history(
    profile_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_profile(profile_id, user, db)
    rows = db.scalars(
        select(WatchHistory)
        .options(joinedload(WatchHistory.content))
        .where(WatchHistory.profile_id == profile_id)
        .order_by(WatchHistory.last_watched_at.desc())
        .limit(200)
    ).all()
    return [_to_item(r) for r in rows]


@router.delete("/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_history(
    content_id: int,
    profile_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_profile(profile_id, user, db)
    row = db.scalar(
        select(WatchHistory).where(
            WatchHistory.profile_id == profile_id, WatchHistory.content_id == content_id
        )
    )
    if row is not None:
        db.delete(row)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(
    profile_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_profile(profile_id, user, db)
    for row in db.scalars(select(WatchHistory).where(WatchHistory.profile_id == profile_id)).all():
        db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import KIDS_RATINGS
from ..database import get_db
from ..deps import get_current_user, get_owned_profile
from ..models import Content, User
from ..schemas import ContentOut

router = APIRouter(prefix="/api/content", tags=["content"])


def _kids_only(profile_id: Optional[int], user: User, db: Session) -> bool:
    """True when the given profile is a kids profile (limits visible titles)."""
    if profile_id is None:
        return False
    return get_owned_profile(profile_id, user, db).is_kids


@router.get("", response_model=List[ContentOut])
def list_content(
    q: Optional[str] = Query(default=None, max_length=100, description="Search title/description"),
    genre: Optional[str] = None,
    profile_id: Optional[int] = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Content)
    if _kids_only(profile_id, user, db):
        stmt = stmt.where(Content.maturity_rating.in_(KIDS_RATINGS))
    if genre:
        stmt = stmt.where(Content.genre == genre)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(Content.title.ilike(like) | Content.description.ilike(like))
    stmt = stmt.order_by(Content.created_at.desc(), Content.id.desc()).limit(limit).offset(offset)
    return db.scalars(stmt).all()


@router.get("/genres", response_model=List[str])
def list_genres(
    profile_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Content.genre).distinct().order_by(Content.genre)
    if _kids_only(profile_id, user, db):
        stmt = stmt.where(Content.maturity_rating.in_(KIDS_RATINGS))
    return db.scalars(stmt).all()


@router.get("/featured", response_model=List[ContentOut])
def featured_content(
    profile_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Content).where(Content.featured.is_(True))
    if _kids_only(profile_id, user, db):
        stmt = stmt.where(Content.maturity_rating.in_(KIDS_RATINGS))
    return db.scalars(stmt.order_by(Content.id.desc()).limit(10)).all()


@router.get("/{content_id}", response_model=ContentOut)
def get_content(
    content_id: int,
    profile_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(Content, content_id)
    if item is None:
        raise HTTPException(404, "Title not found")
    # Kids profiles may not open titles above PG, even via a direct link.
    if _kids_only(profile_id, user, db) and item.maturity_rating not in KIDS_RATINGS:
        raise HTTPException(403, "This title isn't available on a kids profile")
    return item

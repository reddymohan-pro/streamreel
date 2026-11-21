from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..models import Content, Profile, User, WatchHistory
from ..schemas import AdminStats, AdminUserOut, ContentIn, ContentOut, TopTitle

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


# ---------- Dashboard ----------
@router.get("/stats", response_model=AdminStats)
def stats(db: Session = Depends(get_db)):
    top_rows = db.execute(
        select(
            Content.id,
            Content.title,
            func.count(WatchHistory.id).label("viewers"),
            func.coalesce(func.sum(WatchHistory.progress_seconds), 0.0).label("secs"),
        )
        .join(WatchHistory, WatchHistory.content_id == Content.id)
        .group_by(Content.id, Content.title)
        .order_by(func.count(WatchHistory.id).desc(), func.sum(WatchHistory.progress_seconds).desc())
        .limit(5)
    ).all()
    total_seconds = db.scalar(select(func.coalesce(func.sum(WatchHistory.progress_seconds), 0.0)))
    return AdminStats(
        users=db.scalar(select(func.count(User.id))),
        profiles=db.scalar(select(func.count(Profile.id))),
        titles=db.scalar(select(func.count(Content.id))),
        watch_records=db.scalar(select(func.count(WatchHistory.id))),
        total_watch_hours=round(float(total_seconds) / 3600, 2),
        top_titles=[
            TopTitle(id=r.id, title=r.title, viewers=r.viewers, watch_seconds=float(r.secs))
            for r in top_rows
        ],
    )


# ---------- Content management ----------
@router.post("/content", response_model=ContentOut, status_code=status.HTTP_201_CREATED)
def create_content(payload: ContentIn, db: Session = Depends(get_db)):
    item = Content(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/content/{content_id}", response_model=ContentOut)
def update_content(content_id: int, payload: ContentIn, db: Session = Depends(get_db)):
    item = db.get(Content, content_id)
    if item is None:
        raise HTTPException(404, "Title not found")
    for field, value in payload.model_dump().items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/content/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_content(content_id: int, db: Session = Depends(get_db)):
    item = db.get(Content, content_id)
    if item is None:
        raise HTTPException(404, "Title not found")
    db.delete(item)  # related watch history is removed via cascade
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- User management ----------
@router.get("/users", response_model=List[AdminUserOut])
def list_users(db: Session = Depends(get_db)):
    rows = db.execute(
        select(User, func.count(Profile.id))
        .outerjoin(Profile, Profile.user_id == User.id)
        .group_by(User.id)
        .order_by(User.id)
    ).all()
    return [
        AdminUserOut(
            id=u.id,
            email=u.email,
            username=u.username,
            is_admin=u.is_admin,
            created_at=u.created_at,
            profile_count=count,
        )
        for u, count in rows
    ]


@router.patch("/users/{user_id}/admin", response_model=AdminUserOut)
def toggle_admin(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if user_id == admin.id:
        raise HTTPException(400, "You cannot change your own admin status")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    user.is_admin = not user.is_admin
    db.commit()
    count = db.scalar(select(func.count(Profile.id)).where(Profile.user_id == user.id))
    return AdminUserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        is_admin=user.is_admin,
        created_at=user.created_at,
        profile_count=count,
    )


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if user_id == admin.id:
        raise HTTPException(400, "You cannot delete your own account")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

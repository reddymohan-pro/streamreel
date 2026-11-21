from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import MAX_PROFILES_PER_USER
from ..database import get_db
from ..deps import get_current_user, get_owned_profile
from ..models import Profile, User
from ..schemas import ProfileIn, ProfileOut

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


@router.get("", response_model=List[ProfileOut])
def list_profiles(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Profile).where(Profile.user_id == user.id).order_by(Profile.id)).all()


@router.post("", response_model=ProfileOut, status_code=status.HTTP_201_CREATED)
def create_profile(
    payload: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    count = db.scalar(select(func.count(Profile.id)).where(Profile.user_id == user.id))
    if count >= MAX_PROFILES_PER_USER:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"You can have at most {MAX_PROFILES_PER_USER} profiles per account",
        )
    profile = Profile(user_id=user.id, **payload.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.put("/{profile_id}", response_model=ProfileOut)
def update_profile(
    profile_id: int,
    payload: ProfileIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_owned_profile(profile_id, user, db)
    for field, value in payload.model_dump().items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(
    profile_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    profile = get_owned_profile(profile_id, user, db)
    count = db.scalar(select(func.count(Profile.id)).where(Profile.user_id == user.id))
    if count <= 1:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "An account needs at least one profile")
    db.delete(profile)  # watch history is removed via cascade
    db.commit()

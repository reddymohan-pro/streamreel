import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


# ---------- Auth ----------
class RegisterIn(BaseModel):
    email: str = Field(max_length=255)
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6, max_length=72)

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("Enter a valid email address")
        return v

    @field_validator("username")
    @classmethod
    def _check_username(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^[A-Za-z0-9_.-]+$", v):
            raise ValueError("Username may only contain letters, numbers, _ . and -")
        return v


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    username: str
    is_admin: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Profiles ----------
class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    avatar_color: str = "#ff5a36"
    is_kids: bool = False

    @field_validator("name")
    @classmethod
    def _strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Profile name cannot be empty")
        return v

    @field_validator("avatar_color")
    @classmethod
    def _check_color(cls, v: str) -> str:
        if not _COLOR_RE.match(v):
            raise ValueError("avatar_color must be a hex colour like #ff5a36")
        return v


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    avatar_color: str
    is_kids: bool


# ---------- Content ----------
class ContentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    genre: str = Field(min_length=1, max_length=60)
    release_year: Optional[int] = Field(default=None, ge=1888, le=2100)
    duration_seconds: int = Field(default=0, ge=0)
    maturity_rating: str = Field(default="PG", max_length=10)
    video_url: str = Field(min_length=1, max_length=1000)
    thumbnail_url: str = Field(default="", max_length=1000)
    featured: bool = False

    @field_validator("video_url", "thumbnail_url")
    @classmethod
    def _check_url(cls, v: str) -> str:
        v = v.strip()
        # Allow http(s) URLs or site-relative paths only (blocks javascript: etc.)
        if v and not (v.startswith("http://") or v.startswith("https://") or v.startswith("/")):
            raise ValueError("URL must start with http://, https:// or /")
        return v


class ContentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    genre: str
    release_year: Optional[int]
    duration_seconds: int
    maturity_rating: str
    video_url: str
    thumbnail_url: str
    featured: bool
    created_at: datetime


# ---------- Watch history ----------
class ProgressIn(BaseModel):
    profile_id: int
    content_id: int
    progress_seconds: float = Field(ge=0)
    duration_seconds: Optional[float] = Field(default=None, ge=0)


class ProgressOut(BaseModel):
    content_id: int
    progress_seconds: float
    duration_seconds: float
    percent: float
    completed: bool


class HistoryItemOut(BaseModel):
    content: ContentOut
    progress_seconds: float
    duration_seconds: float
    percent: float
    completed: bool
    last_watched_at: datetime


# ---------- Admin ----------
class TopTitle(BaseModel):
    id: int
    title: str
    viewers: int
    watch_seconds: float


class AdminStats(BaseModel):
    users: int
    profiles: int
    titles: int
    watch_records: int
    total_watch_hours: float
    top_titles: List[TopTitle]


class AdminUserOut(UserOut):
    profile_count: int

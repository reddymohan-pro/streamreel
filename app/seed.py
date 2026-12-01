"""First-run seed data: a default admin account and a starter catalogue.

The sample videos are Blender Foundation open movies (hosted by Blender, W3C and
the Internet Archive) plus small clips from W3Schools and MDN. Thumbnails are
real poster frames where one exists, and simple titled placeholder cards for the
rest. Replace any of them from the admin dashboard.
"""
from urllib.parse import quote_plus

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .config import ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_USERNAME, SEED_SAMPLE_CONTENT
from .models import Content, Profile, User
from .security import hash_password

_OLD_HOST = "commondatastorage.googleapis.com"
_PLACEHOLDER_HOST = "https://placehold.co/"

_W3C = "https://media.w3.org/2010/05"
_FALLBACK_VIDEO = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"

# One working clip per title. Titles not listed here use _FALLBACK_VIDEO.
_VIDEO_BY_SLUG = {
    "Sintel": f"{_W3C}/sintel/trailer.mp4",
    "TearsOfSteel": "https://download.blender.org/demo/movies/ToS/tears_of_steel_720p.mov",
    "BigBuckBunny": "https://www.w3schools.com/html/mov_bbb.mp4",
    "ElephantsDream": "https://archive.org/download/ElephantsDream/ed_1024_512kb.mp4",
    "SubaruOutbackOnStreetAndDirt": f"{_W3C}/bunny/movie.mp4",
    "WeAreGoingOnBullrun": f"{_W3C}/video/movie_300.mp4",
    "WhatCarCanYouGetForAGrand": f"{_W3C}/bunny/trailer.mp4",
    "ForBiggerBlazes": _FALLBACK_VIDEO,
    "ForBiggerEscapes": f"{_W3C}/bunny/trailer.mp4",
    "ForBiggerFun": f"{_W3C}/video/movie_300.mp4",
    "ForBiggerJoyrides": f"{_W3C}/bunny/movie.mp4",
    "ForBiggerMeltdowns": f"{_W3C}/sintel/trailer.mp4",
}

# Real poster images. Titles not listed here get a titled placeholder card.
_THUMB_BY_SLUG = {
    "Sintel": f"{_W3C}/sintel/poster.png",
    "BigBuckBunny": f"{_W3C}/bunny/poster.png",
    "ElephantsDream": "https://archive.org/download/ElephantsDream/ElephantsDream.thumbs/ed_1024_000090.jpg",
    "TearsOfSteel": "https://cdn2.hubspot.net/hubfs/2163521/Demo_zone/tears_of_steel_poster.jpg",
}


def _poster(title):
    return _PLACEHOLDER_HOST + "640x360/1b1b2f/ffffff.png?text=" + quote_plus(title)


def _item(slug, title, genre, year, seconds, rating, description, featured=False):
    return dict(
        title=title,
        genre=genre,
        release_year=year,
        duration_seconds=seconds,
        maturity_rating=rating,
        description=description,
        video_url=_VIDEO_BY_SLUG.get(slug, _FALLBACK_VIDEO),
        thumbnail_url=_THUMB_BY_SLUG.get(slug) or _poster(title),
        featured=featured,
    )


SAMPLE_CONTENT = [
    _item("Sintel", "Sintel", "Fantasy", 2010, 888, "PG",
          "A lonely young woman searches a harsh world for the baby dragon she once befriended.", True),
    _item("TearsOfSteel", "Tears of Steel", "Sci-Fi", 2012, 734, "PG",
          "In a near-future Amsterdam, a group of warriors and scientists try to save the world from killer robots.", True),
    _item("BigBuckBunny", "Big Buck Bunny", "Animation", 2008, 596, "G",
          "A giant rabbit with a heart bigger than himself gets his revenge on three bullying rodents."),
    _item("ElephantsDream", "Elephants Dream", "Sci-Fi", 2006, 653, "PG",
          "Two strange characters explore a capricious and seemingly infinite machine."),
    _item("SubaruOutbackOnStreetAndDirt", "Subaru Outback: Street and Dirt", "Documentary", 2012, 594, "PG",
          "A rugged road-test across pavement and gravel in the Outback."),
    _item("WeAreGoingOnBullrun", "We Are Going On Bullrun", "Documentary", 2013, 599, "PG",
          "Hit the road with the Bullrun rally crew for an unfiltered, high-speed adventure."),
    _item("WhatCarCanYouGetForAGrand", "What Car Can You Get For A Grand?", "Documentary", 2013, 596, "PG",
          "How far does a thousand dollars go in the used-car market? Let's find out."),
    _item("ForBiggerBlazes", "For Bigger Blazes", "Shorts", 2013, 15, "G",
          "A quick burst of fire and spectacle in a 15-second teaser."),
    _item("ForBiggerEscapes", "For Bigger Escapes", "Shorts", 2013, 15, "G",
          "Go somewhere new. A 15-second getaway."),
    _item("ForBiggerFun", "For Bigger Fun", "Shorts", 2013, 60, "G",
          "A one-minute burst of pure fun."),
    _item("ForBiggerJoyrides", "For Bigger Joyrides", "Shorts", 2013, 15, "G",
          "Buckle up for a 15-second joyride."),
    _item("ForBiggerMeltdowns", "For Bigger Meltdowns", "Shorts", 2013, 15, "G",
          "Things heat up fast in this 15-second clip."),
]


def _by_title():
    return {c["title"].lower(): c for c in SAMPLE_CONTENT}


def _refresh_media(db: Session) -> None:
    """Point already-saved rows at working links.

    Any row whose video or thumbnail still uses the old, blocked host is fixed,
    whatever its title. Rows you edited in the admin dashboard (and so no longer
    use the old host) are left alone.
    """
    by_title = _by_title()
    rows = db.scalars(
        select(Content).where(
            or_(
                Content.video_url.like(f"%{_OLD_HOST}%"),
                Content.thumbnail_url.like(f"%{_OLD_HOST}%"),
            )
        )
    ).all()
    for row in rows:
        known = by_title.get((row.title or "").lower())
        if _OLD_HOST in (row.video_url or ""):
            row.video_url = known["video_url"] if known else _FALLBACK_VIDEO
        if _OLD_HOST in (row.thumbnail_url or ""):
            row.thumbnail_url = known["thumbnail_url"] if known else _poster(row.title)
    if rows:
        db.commit()


def _upgrade_fallback_videos(db: Session) -> None:
    """Give each sample title its own clip.

    Rows saved earlier all got the shared fallback video. Only rows still on that
    fallback are changed, so videos you set in the admin dashboard are kept.
    """
    by_title = _by_title()
    rows = db.scalars(select(Content).where(Content.video_url == _FALLBACK_VIDEO)).all()
    changed = False
    for row in rows:
        known = by_title.get((row.title or "").lower())
        if known and known["video_url"] != _FALLBACK_VIDEO:
            row.video_url = known["video_url"]
            changed = True
    if changed:
        db.commit()


def _upgrade_thumbnails(db: Session) -> None:
    """Swap placeholder cards for real posters where we have one.

    Only rows still using a placehold.co card are changed, so thumbnails you set
    in the admin dashboard are kept.
    """
    by_title = _by_title()
    rows = db.scalars(
        select(Content).where(Content.thumbnail_url.like(f"{_PLACEHOLDER_HOST}%"))
    ).all()
    changed = False
    for row in rows:
        known = by_title.get((row.title or "").lower())
        if known and not known["thumbnail_url"].startswith(_PLACEHOLDER_HOST):
            row.thumbnail_url = known["thumbnail_url"]
            changed = True
    if changed:
        db.commit()


def seed(db: Session) -> None:
    # Default admin account
    admin = db.scalar(select(User).where(func.lower(User.email) == ADMIN_EMAIL.lower()))
    if admin is None:
        admin = User(
            email=ADMIN_EMAIL.lower(),
            username=ADMIN_USERNAME,
            password_hash=hash_password(ADMIN_PASSWORD),
            is_admin=True,
        )
        db.add(admin)
        db.flush()
        db.add(Profile(user_id=admin.id, name="Admin", avatar_color="#6c5ce7"))
        db.commit()

    # Starter catalogue (only when the table is empty)
    if SEED_SAMPLE_CONTENT and db.scalar(select(func.count(Content.id))) == 0:
        db.add_all([Content(**c) for c in SAMPLE_CONTENT])
        db.commit()

    # Fix links on rows saved earlier with the old host
    _refresh_media(db)

    # Give titles that are stuck on the shared fallback clip their own video
    _upgrade_fallback_videos(db)

    # Replace placeholder thumbnails with real posters where available
    _upgrade_thumbnails(db)
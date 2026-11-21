"""First-run seed data: a default admin account and a starter catalogue.

The sample videos are Blender Foundation open movies and Google's public sample clips,
hosted at commondatastorage.googleapis.com. Replace them from the admin dashboard.
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_USERNAME, SEED_SAMPLE_CONTENT
from .models import Content, Profile, User
from .security import hash_password

_BASE = "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample"


def _item(slug, title, genre, year, seconds, rating, description, featured=False):
    return dict(
        title=title,
        genre=genre,
        release_year=year,
        duration_seconds=seconds,
        maturity_rating=rating,
        description=description,
        video_url=f"{_BASE}/{slug}.mp4",
        thumbnail_url=f"{_BASE}/images/{slug}.jpg",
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

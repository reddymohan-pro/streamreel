# StreamReel

A full-stack video streaming web app built with **FastAPI**, **PostgreSQL** and plain **HTML / CSS / JavaScript**.

Viewers sign up, pick a profile, browse a catalogue, watch videos and pick up exactly where they left off. Admins manage the catalogue and users from a built-in dashboard.

## Features

| Area | What it does |
|------|--------------|
| **Authentication** | Register / sign in with email + password. Passwords hashed with bcrypt, sessions via signed JWT tokens. |
| **Profiles** | Up to 5 profiles per account (name, avatar colour, optional *Kids* profile limited to G / PG titles). Watch history is kept per profile. |
| **Browse & search** | Featured hero banner, rows grouped by genre, title/description search. |
| **Player** | HTML5 video player that saves progress every 5 s, on pause, on finish and when the tab closes. |
| **Continue Watching** | Unfinished titles appear on the home page with a progress bar and "time left". Opening one resumes at the saved position. Titles watched past 95 % count as finished. |
| **Watch history** | Full history page with progress, *Resume / Watch again*, remove one title or clear everything. |
| **Admin dashboard** | Usage stats and most-watched titles; add / edit / delete titles; list users, grant or revoke admin, delete users. |

## Tech stack

- **Backend:** Python 3.10+, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt
- **Database:** PostgreSQL (via `psycopg2`)
- **Frontend:** HTML, CSS, vanilla JavaScript (single-page app with hash routing, no build step)

## Quick start

### Option A: Docker (easiest)

```bash
docker compose up --build
```

Open <http://localhost:8000>.

### Option B: run locally

1. **Create a PostgreSQL database**

   ```bash
   createdb streamreel          # or: psql -c "CREATE DATABASE streamreel;"
   ```

2. **Install dependencies**

   ```bash
   python -m venv .venv
   source .venv/bin/activate    # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configure** (optional if your Postgres uses `postgres:postgres@localhost:5432`)

   ```bash
   cp .env.example .env         # then edit DATABASE_URL and SECRET_KEY
   ```

4. **Run**

   ```bash
   uvicorn app.main:app --reload
   ```

Open <http://localhost:8000>. Tables are created and seeded automatically on first start.

> **Default admin account:** `admin@streamreel.com` / `admin123`
> Change `ADMIN_PASSWORD` (and set a real `SECRET_KEY`) in `.env` before deploying anywhere public.

Interactive API docs are available at <http://localhost:8000/docs>.

## Project structure

```
streamreel/
├── app/
│   ├── main.py            # FastAPI app, startup (create tables + seed), serves the frontend
│   ├── config.py          # Settings from environment / .env
│   ├── database.py        # SQLAlchemy engine + session dependency
│   ├── models.py          # User, Profile, Content, WatchHistory
│   ├── schemas.py         # Pydantic request/response models + validation
│   ├── security.py        # Password hashing and JWT helpers
│   ├── deps.py            # Auth dependencies (current user, admin, profile ownership)
│   ├── seed.py            # Default admin + sample catalogue
│   └── routers/
│       ├── auth.py        # /api/auth/*
│       ├── profiles.py    # /api/profiles/*
│       ├── content.py     # /api/content/*
│       ├── history.py     # /api/history/* (progress, continue watching, history)
│       └── admin.py       # /api/admin/* (stats, content CRUD, users)
├── frontend/
│   ├── index.html
│   ├── css/style.css
│   └── js/
│       ├── api.js         # fetch wrapper + session storage
│       └── app.js         # router and all views
├── tests/api_smoke_test.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Database schema

```
users ──< profiles ──< watch_history >── content
```

- `users`: email, username, password_hash, is_admin
- `profiles`: belongs to a user; name, avatar_color, is_kids
- `content`: title, description, genre, year, duration, maturity_rating, video_url, thumbnail_url, featured
- `watch_history`: one row per (profile, title), enforced by a unique constraint; stores progress, duration, completed flag and last-watched time

Deleting a user, profile or title cascades to the related rows.

## API overview

All endpoints except register/login require `Authorization: Bearer <token>`.

| Method | Path | Notes |
|--------|------|-------|
| POST | `/api/auth/register`, `/api/auth/login` | Returns token + user |
| GET | `/api/auth/me` | Current user |
| GET/POST | `/api/profiles` | List / create (max 5) |
| PUT/DELETE | `/api/profiles/{id}` | Update / delete (keeps at least one) |
| GET | `/api/content?q=&genre=&profile_id=` | Browse and search |
| GET | `/api/content/featured`, `/api/content/genres`, `/api/content/{id}` | |
| POST | `/api/history/progress` | Upsert watch progress (called by the player) |
| GET | `/api/history/progress/{content_id}?profile_id=` | Resume position |
| GET | `/api/history/continue-watching?profile_id=` | Unfinished titles, most recent first |
| GET/DELETE | `/api/history?profile_id=` | Full history / clear |
| DELETE | `/api/history/{content_id}?profile_id=` | Remove one entry |
| GET | `/api/admin/stats` | Admin only |
| POST/PUT/DELETE | `/api/admin/content[/{id}]` | Admin only |
| GET/PATCH/DELETE | `/api/admin/users[/{id}...]` | Admin only |

### How Continue Watching works

1. While a video plays, the browser calls `POST /api/history/progress` with the current time.
2. The server upserts one `watch_history` row per profile and title, and marks it `completed` once ≥ 95 % has been watched.
3. `GET /api/history/continue-watching` returns rows where `completed = false` and at least 3 seconds were watched, newest first.
4. Opening a title calls `GET /api/history/progress/{id}` and seeks the player to the saved position.

## Security notes

- Passwords are hashed with bcrypt; they are never stored or returned in plain text.
- Every history/profile endpoint checks that the profile belongs to the signed-in user, so one account can't read or change another's data.
- Admin routes are protected server-side (not just hidden in the UI).
- User-supplied text is HTML-escaped before rendering, and video/thumbnail URLs are limited to `http(s)://` or site-relative paths.
- Set a strong `SECRET_KEY` and serve over HTTPS in production.

## Running the tests

```bash
pip install httpx
python tests/api_smoke_test.py
```

The script exercises auth, profiles, content, watch history, ownership checks and the admin API against a temporary SQLite database, so no Postgres is needed for it.

## Ideas for next steps

- Alembic migrations instead of `create_all`
- Real video hosting (S3 / HLS) and subtitle tracks
- "My List" / watchlist and ratings
- Refresh tokens, email verification and password reset
- Rate limiting on the login endpoint
- Automated browser tests (Playwright)

## Notes on sample content

The seeded titles point to publicly hosted sample videos (Blender Foundation open movies and Google sample clips). Replace them from **Admin → Content** with your own video URLs.

"""End-to-end API smoke test using FastAPI's TestClient against a temp SQLite DB."""
import os
import sys
import tempfile

tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/test.db"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

failures = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {extra}" if not cond else ""))
    if not cond:
        failures.append(name)


with TestClient(app) as c:
    check("health", c.get("/api/health").json() == {"status": "ok"})
    check("frontend served", c.get("/").status_code in (200, 404))

    # --- auth ---
    r = c.post("/api/auth/register", json={"email": "bob@example.com", "username": "bob", "password": "secret1"})
    check("register 201", r.status_code == 201, r.text)
    tok = r.json()["access_token"]
    H = {"Authorization": f"Bearer {tok}"}
    check("register duplicate 409", c.post("/api/auth/register", json={"email": "BOB@example.com", "username": "bob2", "password": "secret1"}).status_code == 409)
    check("register bad email 422", c.post("/api/auth/register", json={"email": "nope", "username": "bob3", "password": "secret1"}).status_code == 422)
    check("login wrong pw 401", c.post("/api/auth/login", json={"email": "bob@example.com", "password": "bad"}).status_code == 401)
    r = c.post("/api/auth/login", json={"email": "bob@example.com", "password": "secret1"})
    check("login ok", r.status_code == 200 and not r.json()["user"]["is_admin"])
    check("me requires auth", c.get("/api/auth/me").status_code == 401)
    check("me ok", c.get("/api/auth/me", headers=H).json()["username"] == "bob")

    # --- profiles ---
    profs = c.get("/api/profiles", headers=H).json()
    check("default profile created", len(profs) == 1)
    pid = profs[0]["id"]
    r = c.post("/api/profiles", headers=H, json={"name": "Kiddo", "avatar_color": "#00b894", "is_kids": True})
    check("create profile", r.status_code == 201)
    kid = r.json()["id"]
    check("bad color 422", c.post("/api/profiles", headers=H, json={"name": "x", "avatar_color": "red"}).status_code == 422)
    r = c.put(f"/api/profiles/{kid}", headers=H, json={"name": "Kid2", "avatar_color": "#00b894", "is_kids": True})
    check("update profile", r.json()["name"] == "Kid2")
    for i in range(3):
        c.post("/api/profiles", headers=H, json={"name": f"P{i}"})
    check("max 5 profiles", c.post("/api/profiles", headers=H, json={"name": "extra"}).status_code == 400)

    # --- content ---
    allc = c.get("/api/content", headers=H).json()
    check("seeded content", len(allc) == 12, str(len(allc)))
    check("genres", "Sci-Fi" in c.get("/api/content/genres", headers=H).json())
    check("featured", len(c.get("/api/content/featured", headers=H).json()) == 2)
    check("search", [x["title"] for x in c.get("/api/content?q=sintel", headers=H).json()] == ["Sintel"])
    check("genre filter", all(x["genre"] == "Shorts" for x in c.get("/api/content?genre=Shorts", headers=H).json()))
    kids_list = c.get(f"/api/content?profile_id={kid}", headers=H).json()
    check("kids filter hides PG-13+", all(x["maturity_rating"] in ("G", "PG") for x in kids_list))
    check("content 404", c.get("/api/content/9999", headers=H).status_code == 404)
    check("content unauth", c.get("/api/content").status_code == 401)

    # --- watch history / continue watching ---
    sintel = next(x for x in allc if x["title"] == "Sintel")
    other = next(x for x in allc if x["title"] == "Big Buck Bunny")
    cid = sintel["id"]
    dur = sintel["duration_seconds"]
    r = c.post("/api/history/progress", headers=H, json={"profile_id": pid, "content_id": cid, "progress_seconds": 120, "duration_seconds": dur})
    check("save progress", r.status_code == 200 and r.json()["completed"] is False, r.text)
    cw = c.get(f"/api/history/continue-watching?profile_id={pid}", headers=H).json()
    check("continue watching has item", len(cw) == 1 and cw[0]["content"]["id"] == cid and cw[0]["percent"] > 0)
    r = c.get(f"/api/history/progress/{cid}?profile_id={pid}", headers=H).json()
    check("resume position", r["progress_seconds"] == 120)
    c.post("/api/history/progress", headers=H, json={"profile_id": pid, "content_id": cid, "progress_seconds": 300, "duration_seconds": dur})
    hist = c.get(f"/api/history?profile_id={pid}", headers=H).json()
    check("upsert (no duplicate rows)", len(hist) == 1 and hist[0]["progress_seconds"] == 300)
    c.post("/api/history/progress", headers=H, json={"profile_id": pid, "content_id": cid, "progress_seconds": dur, "duration_seconds": dur})
    check("completed leaves continue-watching", c.get(f"/api/history/continue-watching?profile_id={pid}", headers=H).json() == [])
    check("completed stays in history", c.get(f"/api/history?profile_id={pid}", headers=H).json()[0]["completed"] is True)
    c.post("/api/history/progress", headers=H, json={"profile_id": pid, "content_id": other["id"], "progress_seconds": 50})
    check("history per profile isolated", c.get(f"/api/history?profile_id={kid}", headers=H).json() == [])
    check("remove from history", c.delete(f"/api/history/{cid}?profile_id={pid}", headers=H).status_code == 204)
    check("clear history", c.delete(f"/api/history?profile_id={pid}", headers=H).status_code == 204 and c.get(f"/api/history?profile_id={pid}", headers=H).json() == [])

    # --- ownership: another user cannot touch bob's profile ---
    r2 = c.post("/api/auth/register", json={"email": "eve@example.com", "username": "eve", "password": "secret2"})
    HE = {"Authorization": f"Bearer {r2.json()['access_token']}"}
    check("cannot read others' history", c.get(f"/api/history?profile_id={pid}", headers=HE).status_code == 404)
    check("cannot write others' progress", c.post("/api/history/progress", headers=HE, json={"profile_id": pid, "content_id": cid, "progress_seconds": 1}).status_code == 404)
    check("cannot delete others' profile", c.delete(f"/api/profiles/{pid}", headers=HE).status_code == 404)

    # --- admin ---
    check("non-admin blocked", c.get("/api/admin/stats", headers=H).status_code == 403)
    check("non-admin create blocked", c.post("/api/admin/content", headers=H, json={}).status_code == 403)
    a = c.post("/api/auth/login", json={"email": "admin@streamreel.com", "password": "admin123"}).json()
    HA = {"Authorization": f"Bearer {a['access_token']}"}
    check("admin flag", a["user"]["is_admin"] is True)
    new = {"title": "My Film", "description": "d", "genre": "Drama", "release_year": 2024, "duration_seconds": 100, "maturity_rating": "R", "video_url": "https://example.com/v.mp4", "thumbnail_url": "", "featured": False}
    r = c.post("/api/admin/content", headers=HA, json=new)
    check("admin create content", r.status_code == 201, r.text)
    nid = r.json()["id"]
    check("bad url scheme rejected", c.post("/api/admin/content", headers=HA, json={**new, "video_url": "javascript:alert(1)"}).status_code == 422)
    check("admin update content", c.put(f"/api/admin/content/{nid}", headers=HA, json={**new, "title": "Renamed"}).json()["title"] == "Renamed")
    check("kids can't see R title", all(x["id"] != nid for x in c.get(f"/api/content?profile_id={kid}", headers=H).json()))
    check("kids blocked from R title by direct id", c.get(f"/api/content/{nid}?profile_id={kid}", headers=H).status_code == 403)
    check("normal profile can open R title", c.get(f"/api/content/{nid}?profile_id={pid}", headers=H).status_code == 200)
    c.post("/api/history/progress", headers=H, json={"profile_id": pid, "content_id": nid, "progress_seconds": 40})
    st = c.get("/api/admin/stats", headers=HA).json()
    check("stats", st["users"] == 3 and st["titles"] == 13 and len(st["top_titles"]) >= 1, str(st))
    check("admin delete content cascades history", c.delete(f"/api/admin/content/{nid}", headers=HA).status_code == 204 and c.get(f"/api/history?profile_id={pid}", headers=H).json() == [])
    users = c.get("/api/admin/users", headers=HA).json()
    check("admin list users", len(users) == 3)
    bob_id = next(u["id"] for u in users if u["username"] == "bob")
    check("toggle admin", c.patch(f"/api/admin/users/{bob_id}/admin", headers=HA).json()["is_admin"] is True)
    check("can't delete self", c.delete(f"/api/admin/users/{a['user']['id']}", headers=HA).status_code == 400)
    check("delete user", c.delete(f"/api/admin/users/{bob_id}", headers=HA).status_code == 204)

print("\n%d failure(s)" % len(failures))
sys.exit(1 if failures else 0)

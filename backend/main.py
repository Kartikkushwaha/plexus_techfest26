"""
techFEST'26 SLIET - certificate website (FastAPI + Neon PostgreSQL)

Local:   uvicorn main:app --reload --port 8000     then open http://localhost:8000
Render:  uvicorn main:app --host 0.0.0.0 --port $PORT
"""
import hmac
import io
import json
import os
import re
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import timedelta, timezone
from typing import List
from urllib.parse import quote

from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, ".env"))

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from itsdangerous import BadData, URLSafeTimedSerializer  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from starlette.exceptions import HTTPException as StarletteHTTPException  # noqa: E402

missing = [k for k in ("DATABASE_URL", "SECRET_KEY", "ADMIN_PASSWORD") if not os.environ.get(k)]
if missing:
    raise RuntimeError("Missing in backend/.env: " + ", ".join(missing) + ". Copy .env.example to .env first.")

import certificate  # noqa: E402
import db  # noqa: E402
import people  # noqa: E402
from certificate import clean  # noqa: E402

ON_RENDER = bool(os.environ.get("RENDER"))  # Render sets this itself
ORIGINS = [o.strip().rstrip("/") for o in os.environ.get("FRONTEND_ORIGINS", "").split(",") if o.strip()]
IST = timezone(timedelta(hours=5, minutes=30))
MAX_TRIES = 3
MAX_UPLOAD = 20 * 1024 * 1024
ADMIN_HOURS = 12
admin_signer = URLSafeTimedSerializer(os.environ["SECRET_KEY"], salt="admin")
thanks_signer = URLSafeTimedSerializer(os.environ["SECRET_KEY"], salt="thanks")


@asynccontextmanager
async def lifespan(_):
    db.init()
    yield


app = FastAPI(title="techFEST'26 certificates", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Content-Type", "Authorization"],
                   expose_headers=["Content-Disposition", "X-Name", "X-Thanks-Token"], max_age=600)


@app.middleware("http")
async def headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


def fail(status, message, **extra):
    return JSONResponse({"ok": False, "error": message, **extra}, status_code=status)


@app.exception_handler(StarletteHTTPException)
async def _http(_, exc):
    return fail(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def _invalid(_, exc):
    return fail(400, "Some details are missing or not valid.")


# ------------------------------------------------------------------ limits
_hits = defaultdict(deque)


def limited(key, limit, seconds):
    now, q = time.time(), _hits[key]
    while q and now - q[0] > seconds:
        q.popleft()
    if len(_hits) > 20000:
        _hits.clear()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def ip(request: Request):
    # Cloudflare (in front of Render) sets this header; X-Forwarded-For can be faked by visitors.
    if ON_RENDER and request.headers.get("cf-connecting-ip"):
        return request.headers["cf-connecting-ip"]
    return request.client.host if request.client else "?"


def ist(dt):
    return dt.astimezone(IST).strftime("%d-%m-%Y %I:%M %p") if dt else ""


def events():
    return [r["event"] for r in db.all("SELECT DISTINCT event FROM tf_participants ORDER BY event")]


# ------------------------------------------------------------------ participants
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class CertificateIn(BaseModel):
    name: str
    email: str
    phone: str
    event: str
    device: str


class ContactIn(BaseModel):
    device: str
    college: str


class ThanksIn(BaseModel):
    token: str


@app.get("/api/health")
def health():
    try:
        db.one("SELECT 1 AS ok")
        return {"ok": True}
    except Exception:
        return fail(503, "Database is not reachable.")


@app.get("/api/events")
def get_events():
    return {"ok": True, "events": events()}


@app.post("/api/certificate")
def get_certificate(body: CertificateIn, request: Request):
    name, event = clean(body.name)[:120], clean(body.event)[:120]
    phone, device = clean(body.phone)[:20], clean(body.device)[:64]
    email = clean(body.email).lower()[:200]
    if not name or not event or len(device) < 8 or len(people.phone10(phone)) != 10:
        return fail(400, "Please enter your full name, 10-digit mobile number and event.")
    if not EMAIL.fullmatch(email):
        return fail(400, "Please enter a valid email address.")
    # The IP limit is high because a whole hostel can share one internet connection.
    if limited(("dev", device), 10, 60) or limited(("ph", people.phone10(phone)), 10, 60) \
            or limited(("ip", ip(request)), 150, 60):
        return fail(429, "Too many tries. Please wait a minute and try again.")

    p = people.find(name, phone, event)
    if not p:
        tries = record_failure(device, name, email, phone, event)
        text = "You are not in the participants list. Please contact your respective event coordinator."
        return fail(404, text, tries=tries, saved=tries >= MAX_TRIES)
    try:
        pdf = certificate.pdf(p["name"], p["college"], p["event"])
    except LookupError:
        return fail(503, "Certificates are not ready yet. Please check back soon.")

    shown = certificate.nice_name(p["name"])
    with db.cursor() as cur:
        cur.execute("""INSERT INTO tf_downloads (participant_id, name, email, event) VALUES (%s, %s, %s, %s)
                       ON CONFLICT (participant_id) DO UPDATE SET name=EXCLUDED.name, email=EXCLUDED.email,
                       last_at=NOW(), times=tf_downloads.times+1""", (p["id"], shown, email, p["event"]))
        cur.execute("UPDATE tf_access_requests SET status='solved', updated_at=NOW() "
                    "WHERE device=%s AND status='pending'", (device,))
    file = re.sub(r"[^A-Za-z0-9]+", "_", f"{shown}_{p['event']}").strip("_") or "Certificate"
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{file}.pdf"',
        "X-Name": quote(shown), "X-Thanks-Token": thanks_signer.dumps(p["id"])})


def record_failure(device, name, email, phone, event):
    entry = json.dumps([{"name": name, "email": email, "phone": phone, "event": event}])
    row = db.one("""INSERT INTO tf_access_requests (device, name, email, phone, event, entries)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (device) WHERE status = 'pending' DO UPDATE SET
                        name=EXCLUDED.name, email=EXCLUDED.email, phone=EXCLUDED.phone, event=EXCLUDED.event, updated_at=NOW(),
                        tries=tf_access_requests.tries+1,
                        entries=CASE WHEN tf_access_requests.tries < 20
                                THEN tf_access_requests.entries || EXCLUDED.entries ELSE tf_access_requests.entries END
                    RETURNING tries""", (device, name, email, phone, event, entry))
    return row["tries"]


@app.post("/api/contact")
def add_contact(body: ContactIn, request: Request):
    """College name from someone whose 3 tries failed (needed for the certificate)."""
    if limited(("contact", ip(request)), 60, 60):
        return fail(429, "Please wait a minute and try again.")
    college = clean(body.college)[:250]
    if not college:
        return fail(400, "Please enter your full college name.")
    n = db.run("UPDATE tf_access_requests SET college=%s, updated_at=NOW() "
               "WHERE device=%s AND status='pending' AND tries>=%s",
               (college, clean(body.device)[:64], MAX_TRIES))
    return {"ok": True} if n else fail(404, "Please try to download your certificate first.")


@app.post("/api/thanks")
def thanks(body: ThanksIn):
    try:
        pid = thanks_signer.loads(body.token, max_age=7 * 86400)
    except BadData:
        return fail(400, "This page has expired.")
    db.run("""INSERT INTO tf_thank_you (participant_id, name, event)
              SELECT participant_id, name, event FROM tf_downloads WHERE participant_id=%s
              ON CONFLICT (participant_id) DO NOTHING""", (pid,))
    return {"ok": True}


# ------------------------------------------------------------------ admin
class LoginIn(BaseModel):
    password: str


class PersonIn(BaseModel):
    name: str
    email: str = ""
    phone: str
    college: str = ""
    event: str


def need_admin(authorization: str = Header(default="")):
    try:
        admin_signer.loads(authorization.removeprefix("Bearer "), max_age=ADMIN_HOURS * 3600)
    except BadData:
        raise HTTPException(401, "Please log in again.")


admin = [Depends(need_admin)]


def read_upload(file: UploadFile):
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 20 MB.")
    return data


def check_person(body: PersonIn):
    p = {k: clean(v) for k, v in body.model_dump().items()}
    if not p["name"] or not p["event"] or len(people.phone10(p["phone"])) != 10:
        raise HTTPException(400, "Name, 10-digit phone and event are needed.")
    return p


@app.post("/api/admin/login")
def login(body: LoginIn, request: Request):
    if limited(("login", ip(request)), 8, 300):
        return fail(429, "Too many tries. Please wait 5 minutes.")
    if not hmac.compare_digest(body.password.encode(), os.environ["ADMIN_PASSWORD"].encode()):
        return fail(401, "Wrong password.")
    return {"ok": True, "token": admin_signer.dumps("admin")}


@app.get("/api/admin/summary", dependencies=admin)
def summary():
    s = db.one("""SELECT (SELECT COUNT(*) FROM tf_participants) AS participants,
                         (SELECT COUNT(*) FROM tf_downloads) AS downloads,
                         (SELECT COUNT(*) FROM tf_access_requests WHERE status='pending' AND tries>=%s) AS requests,
                         (SELECT COUNT(*) FROM tf_thank_you) AS thanks""", (MAX_TRIES,))
    t = db.all("SELECT key, updated_at FROM tf_templates ORDER BY key")
    return {"ok": True, **s, "events": events(),
            "templates": [{"event": r["key"], "updated": ist(r["updated_at"])} for r in t]}


@app.post("/api/admin/template", dependencies=admin)
def upload_template(file: UploadFile = File(...), event: str = Form("")):
    import psycopg2
    try:
        data, mime = certificate.prepare_template(read_upload(file))
    except ValueError as e:
        return fail(400, str(e))
    db.run("""INSERT INTO tf_templates (key, data, mime) VALUES (%s, %s, %s) ON CONFLICT (key) DO UPDATE
              SET data=EXCLUDED.data, mime=EXCLUDED.mime, updated_at=NOW()""", (clean(event), psycopg2.Binary(data), mime))
    return {"ok": True}


@app.delete("/api/admin/template", dependencies=admin)
def delete_template(event: str = ""):
    db.run("DELETE FROM tf_templates WHERE key=%s", (event,))
    return {"ok": True}


@app.get("/api/admin/preview", dependencies=admin)
def preview(name: str = "", college: str = "", event: str = "", pdf: bool = False):
    args = (clean(name) or "Mohammad Aman", clean(college), clean(event) or "Quiz Nova")
    try:
        if pdf:
            return Response(certificate.pdf(*args), media_type="application/pdf")
        return Response(certificate.preview(*args), media_type="image/jpeg")
    except LookupError as e:
        return fail(404, str(e))


@app.post("/api/admin/import", dependencies=admin)
def import_people(files: List[UploadFile] = File(...), event: str = Form("")):
    results = []
    for f in files:
        try:
            found, bad = people.read_file(f.filename, read_upload(f), clean(event)[:120])
            added, updated = people.save(found)
            results.append({"file": f.filename, "added": added, "updated": updated, "bad_rows": bad})
        except HTTPException:
            raise
        except Exception as e:
            results.append({"file": f.filename, "error": str(e) if isinstance(e, ValueError) else "Could not read this file."})
    return {"ok": True, "results": results}


@app.post("/api/admin/participants", dependencies=admin)
def add_person(body: PersonIn):
    added, _ = people.save([check_person(body)], "manual")
    return {"ok": True, "added": bool(added)}


@app.delete("/api/admin/participants/{pid}", dependencies=admin)
def delete_person(pid: int):
    db.run("DELETE FROM tf_participants WHERE id=%s", (pid,))
    return {"ok": True}


@app.post("/api/admin/requests/{rid}/grant", dependencies=admin)
def grant(rid: int, body: PersonIn):
    p = check_person(body)
    people.save([p], "request")
    db.run("UPDATE tf_access_requests SET status='granted', name=%s, phone=%s, event=%s, email=%s, college=%s, "
           "updated_at=NOW() WHERE id=%s", (p["name"], p["phone"], p["event"], p["email"], p["college"], rid))
    return {"ok": True}


@app.post("/api/admin/requests/{rid}/dismiss", dependencies=admin)
def dismiss(rid: int):
    db.run("UPDATE tf_access_requests SET status='dismissed', updated_at=NOW() WHERE id=%s", (rid,))
    return {"ok": True}


LISTS = {
    "participants": ("""SELECT p.id, p.name, p.email, p.phone, p.college, p.event,
                               CASE WHEN d.participant_id IS NULL THEN 'No' ELSE 'Yes' END AS downloaded
                        FROM tf_participants p LEFT JOIN tf_downloads d ON d.participant_id = p.id
                        ORDER BY p.event, LOWER(p.name)""",
                     ["name", "email", "phone", "college", "event", "downloaded"]),
    "downloads": ("SELECT name, email, event, first_at, last_at, times FROM tf_downloads ORDER BY last_at DESC",
                  ["name", "email", "event", "first_at", "last_at", "times"]),
    "requests": (f"""SELECT id, name, phone, event, email, college, tries, entries, status, updated_at
                     FROM tf_access_requests WHERE tries >= {MAX_TRIES}
                     ORDER BY (status = 'pending') DESC, updated_at DESC""",
                 ["name", "phone", "event", "email", "college", "tries", "entries", "status", "updated_at"]),
    "thanks": ("SELECT name, event, clicked_at FROM tf_thank_you ORDER BY clicked_at DESC",
               ["name", "event", "clicked_at"]),
}


def load_list(kind):
    if kind not in LISTS:
        raise HTTPException(404, "Unknown list.")
    rows = [dict(r) for r in db.all(LISTS[kind][0])]
    for r in rows:
        for k, v in r.items():
            if hasattr(v, "astimezone"):
                r[k] = ist(v)
    return rows


@app.get("/api/admin/list/{kind}", dependencies=admin)
def get_list(kind: str):
    rows = load_list(kind)
    if kind == "requests":  # show who they might be in the participants list
        known = db.all("SELECT name, email, phone, phone10, college, event FROM tf_participants")
        by_phone, by_name = defaultdict(list), defaultdict(list)
        for k in known:
            by_phone[k["phone10"]].append(k)
            by_name[people.match_name(k["name"])].append(k)
        for r in rows:
            if r["status"] != "pending":
                continue
            seen = {}
            for e in r["entries"]:
                for k in by_phone[people.phone10(e["phone"])] + by_name[people.match_name(e["name"])]:
                    seen[(k["phone10"], k["event"])] = {x: k[x] for x in ("name", "email", "phone", "college", "event")}
            r["matches"] = list(seen.values())[:8]
    return {"ok": True, "rows": rows}


@app.get("/api/admin/export/{kind}", dependencies=admin)
def export(kind: str):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    rows, cols = load_list(kind), LISTS[kind][1]
    wb = Workbook()
    ws = wb.active
    ws.title = kind.capitalize()
    ws.append([c.replace("_", " ").title() for c in cols])
    for r in rows:
        if "entries" in r:
            r["entries"] = " | ".join(f"{e['name']}, {e['phone']}, {e['event']}" for e in r["entries"])
        ws.append([None] * len(cols))
        for i, c in enumerate(cols, 1):
            cell = ws.cell(ws.max_row, i, r[c])
            if isinstance(r[c], str):  # text stays text: phone digits are kept, "=..." can't run
                cell.data_type, cell.number_format = "s", "@"
    for i, c in enumerate(ws[1]):
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1E4A7B")
        ws.column_dimensions[c.column_letter].width = min(70, max(12, *(len(str(r[cols[i]])) + 3 for r in rows))) if rows else 18
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{kind}.xlsx"'})


# On your own computer the backend also shows the website, so one command runs everything.
FRONTEND = os.path.join(os.path.dirname(HERE), "frontend")
if not ON_RENDER and os.path.isdir(FRONTEND):
    app.mount("/", StaticFiles(directory=FRONTEND, html=True))
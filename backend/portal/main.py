"""Layanan internal. Hanya gateway KevInside yang menetapkan aktor dan role."""

import base64
import hmac
import json
from pathlib import Path
import re
import threading

from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.responses import FileResponse, JSONResponse
import psycopg
from psycopg.rows import dict_row
from .attempts import attempt, home
from .bank import check, manage

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
slots = threading.BoundedSemaphore(6)


@app.exception_handler(HTTPException)
async def rejected(request, exc):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


def database():
    check(slots.acquire(blocking=False), "Layanan sibuk, coba lagi", 503)
    try:
        with psycopg.connect(row_factory=dict_row, connect_timeout=4) as db:
            yield db
    finally:
        slots.release()


@app.get("/health")
def health(db=Depends(database, scope="function")):
    check(
        db.execute("SELECT 1 FROM exam_bridge WHERE ready").fetchone(),
        "Belum siap",
        503,
    )
    return {"status": "ok"}


def identity(request: Request, db=Depends(database, scope="function")):
    row = db.execute("SELECT token FROM exam_bridge WHERE ready").fetchone()
    check(
        row
        and hmac.compare_digest(row["token"], request.headers.get("x-exam-token", "")),
        "Akses ditolak",
        403,
    )
    return (
        int(request.headers["x-exam-id"]),
        base64.b64decode(request.headers["x-exam-name"]).decode(),
        request.headers.get("x-exam-admin") == "true",
    )


@app.get("/ui/{asset:path}")
def ui(asset: str, actor=Depends(identity, scope="function")):
    check(
        re.fullmatch(r"index\.html|assets/[a-zA-Z0-9_-]+\.(js|css)", asset),
        "Aset tidak ditemukan",
        404,
    )
    path = Path("ui") / asset
    check(path.is_file(), "Aset tidak ditemukan", 404)
    return FileResponse(
        path,
        headers={
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'self'; object-src 'none'; base-uri 'none'"
        },
    )


@app.get("/images/{digest}")
def diagram(
    digest: str,
    actor=Depends(identity, scope="function"),
    db=Depends(database, scope="function"),
):
    uid, _, admin = actor
    row = db.execute(
        """SELECT content FROM exam_images WHERE digest=%s AND (%s OR EXISTS(
        SELECT FROM exam_runs r,jsonb_array_elements(r.questions) q
        WHERE r.user_id=%s AND q->'images' ? %s))""",
        (digest, admin, uid, digest),
    ).fetchone()
    check(row, "Diagram tidak ditemukan", 404)
    return Response(
        bytes(row["content"]),
        media_type="image/png",
        headers={"X-Content-Type-Options": "nosniff"},
    )


async def payload(request: Request):
    raw = await request.body()
    check(len(raw) <= 1000000, "Data terlalu besar", 413)
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise HTTPException(400, "Data tidak valid") from exc


@app.post("/{action}")
def execute(
    action: str,
    d=Depends(payload),
    actor=Depends(identity, scope="function"),
    db=Depends(database, scope="function"),
):
    uid, name, admin = actor
    try:
        if action == "home":
            return home(db, uid, name, admin)
        if action in ("start", "run", "save", "submit", "grade"):
            return attempt(db, uid, name, admin, action, d)
        check(admin, "Khusus admin", 403)
        return manage(db, action, d)
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        psycopg.DataError,
        psycopg.IntegrityError,
    ) as exc:
        raise HTTPException(400, "Periksa data ujian") from exc

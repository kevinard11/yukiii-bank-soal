import base64
import hashlib
import re
import uuid

from fastapi import HTTPException
from psycopg.types.json import Jsonb


def check(ok, message="Periksa isian dan kunci jawaban", code=400):
    if not ok:
        raise HTTPException(code, message)


def text(value, limit):
    return (
        isinstance(value, str) and 0 < len(value.strip()) <= limit and "\0" not in value
    )


def valid_options(q, values):
    if not isinstance(values, list) or not all(type(i) is int for i in values):
        return False
    if q["kind"] == "choice":
        return len(set(values)) == len(values) and all(
            0 <= i < len(q["items"]) for i in values
        )
    return len(values) == len(q["items"]) and all(
        -1 <= i < len(q["groups"]) for i in values
    )


def question(db, data):
    q = {
        k: v
        for k, v in data.items()
        if k
        in (
            "id",
            "subject",
            "page",
            "prompt",
            "kind",
            "active",
            "key",
            "items",
            "groups",
            "images",
        )
    }
    q["id"] = q.get("id") or "Q-" + uuid.uuid4().hex
    check(
        re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}", q["id"])
        and q["id"] not in ("constructor", "prototype", "toString")
    )
    q["subject"] = q.get("subject") or "Umum"
    check(text(q["subject"], 80) and text(q["prompt"], 40000))
    check(type(q["active"]) is bool and q["kind"] in ("choice", "match", "essay"))
    for key in ("images", "key", "items", "groups"):
        q[key] = q.get(key) or []
        check(isinstance(q[key], list) and len(q[key]) <= 100)
    check(len(q["images"]) <= 4)
    for image in q["images"]:
        check(
            db.execute("SELECT 1 FROM exam_images WHERE digest=%s", (image,)).fetchone()
        )
    if q["kind"] == "essay":
        q["key"] = q["groups"] = q["items"] = []
    elif q["active"]:
        check(len(q["items"]) >= 2 and all(text(s, 10000) for s in q["items"]))
        check(q["key"] and valid_options(q, q["key"]) and max(q["key"]) >= 0)
        if q["kind"] == "match":
            check(all(text(s, 2000) for s in q["groups"]))
    return q


def save_image(db, data):
    raw = base64.b64decode(data, validate=True)
    # Gateway KevInside telah mendekode PNG dan memeriksa dimensi sebelum meneruskannya.
    check(
        len(raw) <= 750000 and raw.startswith(b"\x89PNG\r\n\x1a\n"),
        "Diagram PNG tidak valid",
    )
    digest = hashlib.sha256(raw).hexdigest()
    db.execute(
        "INSERT INTO exam_images VALUES(%s,%s) ON CONFLICT DO NOTHING", (digest, raw)
    )
    return digest


def save_exam(db, d):
    d.setdefault("shuffle", False)
    d.setdefault("review", False)
    c = {
        k: d[k]
        for k in (
            "title",
            "minutes",
            "passing",
            "tries",
            "count",
            "ids",
            "review",
            "shuffle",
        )
    }
    check(
        text(c["title"], 300)
        and type(c["review"]) is bool
        and type(c["shuffle"]) is bool
    )
    for k, limit in (
        ("minutes", 720),
        ("passing", 100),
        ("tries", 100),
        ("count", 500),
    ):
        check(type(c[k]) is int and 1 <= c[k] <= limit)
    ids = c["ids"]
    check(
        isinstance(ids, list)
        and len(set(ids)) == len(ids) <= 5000
        and all(text(i, 80) for i in ids)
    )
    rows = db.execute(
        "SELECT body->'active' AS active FROM exam_questions WHERE id=ANY(%s)", (ids,)
    ).fetchall()
    check(
        len(rows) == len(ids) and any(row["active"] for row in rows),
        "Pilih minimal satu soal aktif",
    )
    if d.get("id"):
        check(
            db.execute(
                "UPDATE exams SET config=%s WHERE id=%s", (Jsonb(c), d["id"])
            ).rowcount
        )
        return d["id"]
    return db.execute(
        "INSERT INTO exams(config) VALUES(%s) RETURNING id", (Jsonb(c),)
    ).fetchone()["id"]


def manage(db, action, d):
    if action == "image":
        return save_image(db, d)
    if action == "exam":
        return save_exam(db, d)
    if action == "assign":
        check(
            type(d["on"]) is bool and type(d["user"]) is int and type(d["exam"]) is int
        )
        query = (
            "INSERT INTO exam_assignments(exam,user_id) VALUES (%s,%s) ON CONFLICT DO NOTHING"
            if d["on"]
            else "DELETE FROM exam_assignments WHERE exam=%s AND user_id=%s"
        )
        db.execute(query, (d["exam"], d["user"]))
        return True
    check(action in ("import", "question"))
    rows = d if action == "import" else [d]
    check(isinstance(rows, list) and 1 <= len(rows) <= 500)
    query = "INSERT INTO exam_questions(id,body) VALUES(%s,%s) ON CONFLICT DO NOTHING"
    if action == "question":
        query = "INSERT INTO exam_questions(id,body) VALUES(%s,%s) ON CONFLICT(id) DO UPDATE SET body=excluded.body"
    added = 0
    for item in rows:
        q = question(db, item)
        added += db.execute(query, (q["id"], Jsonb(q))).rowcount
    return added

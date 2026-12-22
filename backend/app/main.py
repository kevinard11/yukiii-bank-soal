import os, sqlite3, secrets, json, hashlib, time, random
from pathlib import Path
from contextlib import contextmanager
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.staticfiles import StaticFiles

root = Path(__file__).resolve().parents[2]
data = Path(os.getenv("DATA_DIR", root / "data"))
data.mkdir(exist_ok=True)
app = FastAPI(docs_url=None, redoc_url=None)
now = lambda: int(time.time())


@contextmanager
def database():
    db = sqlite3.connect(data / "exam.db", timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("begin immediate")
            yield db
    finally:
        db.close()


def password(value, salt=None):
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + "."
        + hashlib.pbkdf2_hmac("sha256", value.encode(), salt.encode(), 600000).hex()
    )


with database() as db:
    db.executescript(
        """
 CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,pw TEXT,admin INTEGER);
 CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,name TEXT,expires INTEGER);
 CREATE TABLE IF NOT EXISTS exams(id INTEGER PRIMARY KEY,config TEXT);
 CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY,body TEXT);
 CREATE TABLE IF NOT EXISTS assignments(name TEXT,exam INTEGER,PRIMARY KEY(name,exam));
 CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY,name TEXT,exam INTEGER,deadline INTEGER,config TEXT,questions TEXT,answers TEXT,marks TEXT,finished INTEGER,grades TEXT);
 """
    )
    if not db.execute("select 1 from users").fetchone():
        pw = os.getenv("ADMIN_PASSWORD") or secrets.token_urlsafe(12)
        if not os.getenv("ADMIN_PASSWORD"):
            path = data / "admin.txt"
            path.touch(mode=0o600)
            path.write_text(pw + "\n")
        db.execute("insert into users values(?,?,1)", ("admin", password(pw)))
        bank = json.loads((root / "backend/bank/ccna.json").read_text())
        db.executemany(
            "insert into questions values(?,?)",
            [(q["id"], json.dumps(q)) for q in bank],
        )
        cfg = dict(
            title="Cisco CCNA 200-301 · 2026",
            minutes=120,
            count=60,
            passing=80,
            tries=3,
            shuffle=True,
            review=True,
            ids=[q["id"] for q in bank],
        )
        db.execute("insert into exams(config) values(?)", (json.dumps(cfg),))


def check(ok, msg="Data tidak valid", code=400):
    if not ok:
        raise HTTPException(code, msg)


def grade(q, a):
    if q["kind"] == "choice":
        return isinstance(a, list) and sorted(a) == sorted(q["key"])
    if q["kind"] == "match":
        return a == q["key"]
    return False


def readrun(row, detail=False, admin=False):
    r = dict(row)
    for field in ["config", "questions", "answers", "marks", "grades"]:
        r[field] = json.loads(r[field])
    qs = r.pop("questions")
    scores = [
        (
            r["grades"].get(q["id"])
            if q["kind"] == "essay"
            else int(grade(q, r["answers"].get(q["id"])))
        )
        for q in qs
    ]
    r["pending"] = None in scores
    r["score"] = (
        round(sum(scores) * 100 / len(qs), 2)
        if r["finished"] and not r["pending"]
        else None
    )
    if detail:
        reveal = admin or (r["finished"] and r["config"]["review"])
        for q in qs:
            q["needed"] = sum(x != -1 for x in q["key"])
            if not reveal:
                q.pop("key")
        r["questions"] = qs
        if reveal:
            r["scores"] = scores
    else:
        for key in ["marks", "answers", "grades"]:
            del r[key]
    r["config"].pop("ids", None)
    return r


@app.post("/api/{action}")
def api(action: str, d: dict, request: Request, response: Response):
    check(request.headers.get("X-Exam") == "1", "Permintaan ditolak", 403)
    response.headers["Cache-Control"] = "no-store"
    token = request.cookies.get("ujian", "")
    with database() as db:
        sql = db.execute

        def one(query, *args):
            row = sql(query, args).fetchone()
            check(row is not None, "Data tidak ditemukan", 404)
            return row

        sql("delete from sessions where expires<=?", (now(),))
        if action == "login":
            user = sql("select * from users where name=?", (d.get("name"),)).fetchone()
            check(
                user
                and secrets.compare_digest(
                    password(d["password"], user["pw"].split(".")[0]), user["pw"]
                ),
                "Nama pengguna atau kata sandi salah",
                401,
            )
            token = secrets.token_urlsafe(32)
            sql(
                "insert into sessions values(?,?,?)",
                (token, user["name"], now() + 86400),
            )
            response.set_cookie(
                "ujian",
                token,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
            )
            return True
        if action == "logout":
            sql("delete from sessions where token=?", (token,))
            response.delete_cookie("ujian")
            return True
        user = sql(
            "select users.* from sessions join users using(name) where token=?",
            (token,),
        ).fetchone()
        check(user, "Silakan masuk kembali", 401)
        name, admin = user["name"], bool(user["admin"])
        sql(
            "update runs set finished=deadline where finished is null and deadline<=?",
            (now(),),
        )
        if action == "password":
            check(
                password(d["old"], user["pw"].split(".")[0]) == user["pw"]
                and len(d["password"]) >= 8,
                "Periksa kata sandi lama dan panjang sandi baru",
            )
            sql("update users set pw=? where name=?", (password(d["password"]), name))
            sql("delete from sessions where name=? and token<>?", (name, token))
            return True
        if action in ["run", "save", "submit", "grade"]:
            row = one("select * from runs where id=?", d["id"])
            check(admin or row["name"] == name, "Akses ditolak", 403)
            if action == "grade":
                check(admin and row["finished"])
                grades = json.loads(row["grades"])
                for q in json.loads(row["questions"]):
                    if q["kind"] == "essay":
                        v = d["grades"].get(q["id"])
                        check(v in [0, 1], "Nilai semua esai")
                        grades[q["id"]] = v
                sql(
                    "update runs set grades=? where id=?",
                    (json.dumps(grades), row["id"]),
                )
            if action in ["save", "submit"] and not row["finished"]:
                check(name == row["name"])
                qs = json.loads(row["questions"])
                for q in qs:
                    a = d["answers"].get(q["id"])
                    if a is None:
                        continue
                    if q["kind"] == "essay":
                        check(isinstance(a, str) and len(a) <= 10000)
                    else:
                        check(isinstance(a, list) and all(type(x) == int for x in a))
                sql(
                    "update runs set answers=?,marks=?,finished=? where id=?",
                    (
                        json.dumps(d["answers"]),
                        json.dumps(d["marks"]),
                        now() if action == "submit" else None,
                        row["id"],
                    ),
                )
                if action == "save":
                    return True
            return readrun(one("select * from runs where id=?", row["id"]), True, admin)
        bank = {r["id"]: json.loads(r["body"]) for r in sql("select * from questions")}
        exams = {
            r["id"]: dict(json.loads(r["config"]), id=r["id"])
            for r in sql("select * from exams")
        }

        def pool(e):
            return [bank[i] for i in e["ids"] if bank[i]["active"]]

        if action == "home":
            assignments = [dict(r) for r in sql("select * from assignments")]
            es = []
            for e in exams.values():
                if admin or dict(name=name, exam=e["id"]) in assignments:
                    e["size"] = min(e["count"], len(pool(e)))
                    if not admin:
                        e.pop("ids")
                    es.append(e)
            runs = [
                readrun(r)
                for r in sql(
                    "select * from runs where ? or name=? order by id desc",
                    (admin, name),
                )
            ]
            result = dict(name=name, admin=admin, exams=es, runs=runs)
            if admin:
                result.update(
                    bank=list(bank.values()),
                    users=[r[0] for r in sql("select name from users where admin=0")],
                    assignments=assignments,
                )
            return result
        if action == "start":
            eid = d["id"]
            check(
                not admin
                and sql(
                    "select 1 from assignments where name=? and exam=?", (name, eid)
                ).fetchone(),
                "Ujian belum ditugaskan",
                403,
            )
            e = exams[eid]
            rows = sql(
                "select * from runs where name=? and exam=?", (name, eid)
            ).fetchall()
            for row in rows:
                if not row["finished"]:
                    return readrun(row, True)
            check(len(rows) < e["tries"], "Batas percobaan tercapai")
            qs = pool(e)
            check(qs, "Belum ada soal aktif")
            if e["shuffle"]:
                random.SystemRandom().shuffle(qs)
            rid = sql(
                "insert into runs(name,exam,deadline,config,questions,answers,marks,grades) values(?,?,?,?,?,'{}','[]','{}')",
                (
                    name,
                    eid,
                    now() + 60 * e["minutes"],
                    json.dumps(e),
                    json.dumps(qs[: e["count"]]),
                ),
            ).lastrowid
            return readrun(one("select * from runs where id=?", rid), True)
        check(admin, "Khusus admin", 403)
        if action == "user":
            n = d["name"].strip()
            check(
                n
                and len(d["password"]) >= 8
                and not sql("select 1 from users where name=?", (n,)).fetchone(),
                "Nama sudah digunakan atau sandi kurang dari 8 karakter",
            )
            sql("insert into users values(?,?,0)", (n, password(d["password"])))
        elif action == "assign":
            check(
                d["exam"] in exams
                and not one("select admin from users where name=?", d["name"])[0]
            )
            sql(
                (
                    "insert or ignore into assignments values(?,?)"
                    if d["on"]
                    else "delete from assignments where name=? and exam=?"
                ),
                (d["name"], d["exam"]),
            )
        elif action == "exam":
            check(
                d["title"].strip()
                and all(
                    type(d[k]) == int and 1 <= d[k] <= m
                    for k, m in [
                        ("minutes", 720),
                        ("count", 5000),
                        ("passing", 100),
                        ("tries", 100),
                    ]
                )
            )
            check(
                set(d["ids"]) <= bank.keys()
                and len(set(d["ids"])) == len(d["ids"])
                and pool(d),
                "Pilih minimal satu soal aktif",
            )
            if d.get("id"):
                sql("update exams set config=? where id=?", (json.dumps(d), d["id"]))
            else:
                sql("insert into exams(config) values(?)", (json.dumps(d),))
        elif action == "question":
            qid = d.get("id") or "Q-" + secrets.token_hex(4)
            d["id"] = qid
            d["images"] = bank.get(qid, {}).get("images", [])
            check(d["prompt"].strip() and d["kind"] in ["match", "choice", "essay"])
            items, key = d["items"], d["key"]
            if d["kind"] != "essay":
                check(
                    len(items) >= 2 and all(s.strip() for s in items) and key,
                    "Lengkapi opsi dan kunci",
                )
                if d["kind"] == "choice":
                    check(all(i in range(len(items)) for i in key))
                else:
                    check(
                        len(items) == len(key)
                        and any(i >= 0 for i in key)
                        and all(i in range(-1, len(d["groups"])) for i in key)
                        and all(g.strip() for g in d["groups"]),
                        "Periksa kelompok dan pasangan",
                    )
            sql("insert or replace into questions values(?,?)", (qid, json.dumps(d)))
        else:
            check(False)
        return True


@app.get("/api/time/now")
def clock():
    return now()


app.mount("/images", StaticFiles(directory=root / "backend/bank/images"))
app.mount(
    "/", StaticFiles(directory=root / "frontend/dist", html=True, check_dir=False)
)

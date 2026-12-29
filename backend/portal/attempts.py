import secrets
import time
from decimal import Decimal, ROUND_HALF_UP
from psycopg.types.json import Jsonb
from .bank import check, valid_options


def start(db, uid, name, exam):
    assignment = db.execute(
        """SELECT config FROM exams JOIN exam_assignments a ON a.exam=id
        WHERE user_id=%s AND id=%s FOR UPDATE OF a""",
        (uid, exam),
    ).fetchone()
    check(assignment, "Ujian tidak ditemukan", 404)
    config = assignment["config"]
    rows = db.execute(
        "SELECT id,finished FROM exam_runs WHERE user_id=%s AND exam=%s", (uid, exam)
    ).fetchall()
    for row in rows:
        if row["finished"] is None:
            return row["id"]
    check(len(rows) < config["tries"], "Batas percobaan tercapai")
    ids = config.pop("ids")
    pool = [
        row["body"]
        for row in db.execute(
            """SELECT body FROM unnest(%s::text[]) WITH ORDINALITY pool(qid,pos)
        JOIN exam_questions ON id=qid WHERE (body->>'active')::boolean ORDER BY pos""",
            (ids,),
        )
    ]
    check(pool, "Belum ada soal aktif")
    if config["shuffle"]:
        secrets.SystemRandom().shuffle(pool)
    questions = pool[: config["count"]]
    config["size"] = len(questions)
    db.execute(
        "INSERT INTO exam_names VALUES(%s,%s) ON CONFLICT(user_id) DO UPDATE SET name=excluded.name",
        (uid, name),
    )
    return db.execute(
        """INSERT INTO exam_runs(exam,user_id,deadline,config,questions)
        VALUES(%s,%s,%s,%s,%s) RETURNING id""",
        (
            exam,
            uid,
            int(time.time()) + 60 * config["minutes"],
            Jsonb(config),
            Jsonb(questions),
        ),
    ).fetchone()["id"]


def evaluate(q, r):
    answer = r["answers"].get(q["id"])
    if q["kind"] == "essay":
        check(answer is None or isinstance(answer, str) and len(answer) <= 10000)
        return r["grades"].get(q["id"])
    if answer is None:
        return 0
    check(valid_options(q, answer))
    if q["kind"] == "match":
        return int(answer == q["key"])
    check(len(answer) <= len(q["key"]))
    return int(sorted(answer) == sorted(q["key"]))


def attempt(db, uid, name, admin, action, d):
    rid = d["id"]
    check(type(rid) is int and rid > 0)
    if action == "start":
        check(not admin, "Akses ditolak", 403)
        rid = start(db, uid, name, rid)
    r = db.execute(
        """SELECT r.*,n.name FROM exam_runs r JOIN exam_names n USING(user_id)
        WHERE id=%s AND (user_id=%s OR %s) FOR UPDATE OF r""",
        (rid, uid, admin),
    ).fetchone()
    check(r, "Ujian tidak ditemukan", 404)
    r.pop("user_id")
    r["now"] = int(time.time())
    dirty = False
    if r["finished"] is None and r["deadline"] <= r["now"]:
        r["finished"] = r["deadline"]
        dirty = True
    if action in ("save", "submit"):
        check(not admin, "Akses ditolak", 403)
        if r["finished"] is None:
            ids = {q["id"] for q in r["questions"]}
            check(isinstance(d["answers"], dict) and d["answers"].keys() <= ids)
            check(
                isinstance(d["marks"], list)
                and len(d["marks"]) <= len(ids)
                and set(d["marks"]) <= ids
            )
            r.update(answers=d["answers"], marks=d["marks"])
            if action == "submit":
                r["finished"] = r["now"]
            dirty = True
    if action == "grade":
        check(admin and r["finished"] is not None, "Akses ditolak", 403)
        for q in r["questions"]:
            if q["kind"] == "essay":
                v = d["grades"].get(q["id"])
                check(type(v) is int and v in (0, 1), "Nilai semua esai")
                r["grades"][q["id"]] = v
        dirty = True
    scores = [evaluate(q, r) for q in r["questions"]]
    r["pending"] = None in scores
    if r["finished"] and not r["pending"]:
        r["score"] = float(
            (Decimal(sum(scores) * 100) / len(scores)).quantize(
                Decimal(".01"), rounding=ROUND_HALF_UP
            )
        )
    if dirty:
        db.execute(
            "UPDATE exam_runs SET answers=%s,marks=%s,grades=%s,score=%s,finished=%s WHERE id=%s",
            (
                Jsonb(r["answers"]),
                Jsonb(r["marks"]),
                Jsonb(r["grades"]),
                r["score"],
                r["finished"],
                rid,
            ),
        )
    if action == "save" and not r["finished"]:
        return True
    reveal = r["finished"] and (admin or r["config"].get("review"))
    if reveal:
        r["scores"] = scores
    for q in r["questions"]:
        q["needed"] = sum(x >= 0 for x in q.get("key", []))
        if not reveal:
            q.pop("key", None)
    return r


def home(db, uid, name, admin):
    for row in db.execute(
        """SELECT id FROM exam_runs WHERE finished IS NULL AND deadline<=%s
        AND (user_id=%s OR %s) ORDER BY id""",
        (int(time.time()), uid, admin),
    ).fetchall():
        attempt(db, uid, name, admin, "run", row)
    exams = []
    for row in db.execute(
        """SELECT id,config, (SELECT count(*) FROM jsonb_array_elements_text(config->'ids') item
        JOIN exam_questions ON id=item WHERE (body->>'active')::boolean) AS active
        FROM exams e WHERE %s OR EXISTS(SELECT FROM exam_assignments WHERE exam=e.id AND user_id=%s)
        ORDER BY id""",
        (admin, uid),
    ):
        c = row["config"]
        c.update(id=row["id"], size=min(c["count"], row["active"]))
        if not admin:
            c.pop("ids", None)
        exams.append(c)
    runs = db.execute(
        """SELECT id,exam,name,deadline,finished,config,score::float8,score IS NULL AS pending
        FROM exam_runs JOIN exam_names USING(user_id) WHERE %s OR user_id=%s ORDER BY id DESC""",
        (admin, uid),
    ).fetchall()
    data = dict(name=name, admin=admin, exams=exams, runs=runs)
    if admin:
        data["bank"] = [
            row["body"]
            for row in db.execute("SELECT body FROM exam_questions ORDER BY id")
        ]
        data["assignments"] = db.execute("SELECT * FROM exam_assignments").fetchall()
    return data

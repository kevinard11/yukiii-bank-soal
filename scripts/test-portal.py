"""Uji migrasi dengan bank lama, hasil, sesi aktif dan akun yang tidak ditugaskan."""

from portal.migrate import SCHEMA, connect_source, migrate
from portal.attempts import attempt, home
from portal.bank import manage
import psycopg
from psycopg.rows import dict_row
from fastapi import HTTPException

with connect_source() as old:
    old.execute(SCHEMA)
    old.execute(
        """CREATE TABLE public."user"(user_id bigint PRIMARY KEY,username text);
    INSERT INTO public."user" VALUES(4,'Rani'),(5,'Budi');
    INSERT INTO exam_images VALUES ('img','abc');
    INSERT INTO exam_questions VALUES('13.1','{"id":"13.1","kind":"choice","active":true,"prompt":"Tes","images":["img"],"items":["a","b"],"key":[0]}');
    INSERT INTO exams(config) VALUES('{"ids":["13.1"],"title":"Tes","count":1,"tries":3,"minutes":30,"review":false,"shuffle":false,"passing":80}');
    INSERT INTO exam_assignments VALUES(1,4);
    INSERT INTO exam_runs(exam,user_id,deadline,config,questions,answers,marks,finished,score)
        SELECT 1,4,10,config-'ids',jsonb_build_array(body),'{"13.1":[0]}','[]',8,100 FROM exams,exam_questions;
    INSERT INTO exam_runs(exam,user_id,deadline,config,questions,answers,marks)
        SELECT 1,4,4102444800,config-'ids',jsonb_build_array(body),'{"13.1":[1]}','["13.1"]' FROM exams,exam_questions;"""
    )
migrate()
with connect_source() as old:
    try:
        old.execute("DELETE FROM exam_assignments")
        raise AssertionError("Sumber belum terkunci")
    except psycopg.errors.RaiseException:
        pass
with psycopg.connect(row_factory=dict_row) as db:
    assert db.execute("SELECT content FROM exam_images").fetchone()["content"] == b"abc"
    assert home(db, 5, "Budi", False)["exams"] == []
    r = attempt(db, 4, "Rani", False, "start", {"id": 1})
    assert r["id"] == 2 and r["answers"] == {"13.1": [1]} and r["marks"] == ["13.1"]
    assert "key" not in r["questions"][0]
    assert home(db, 4, "Rani", False)["runs"][-1]["score"] == 100
    try:
        attempt(db, 5, "Budi", False, "run", {"id": 2})
        raise AssertionError("Peserta lain dapat membaca ujian")
    except HTTPException as exc:
        assert exc.status_code == 404
    attempt(
        db, 4, "Rani", False, "submit", {"id": 2, "answers": {"13.1": [0]}, "marks": []}
    )
    assert attempt(db, 4, "Rani", False, "start", {"id": 1})["id"] == 3
    manage(
        db,
        "question",
        dict(subject="Linux", kind="essay", prompt="Nama distro?", active=True),
    )
migrate()
with psycopg.connect(row_factory=dict_row) as db:
    state = home(db, 1, "admin", True)
    assert len(state["runs"]) == 3 and len(state["bank"]) == 2
    assert {q["subject"] for q in state["bank"]} == {"CCNA", "Linux"}
print("Migrasi data lama, isolasi, sesi aktif, nilai, ID dan migrasi ulang lulus.")

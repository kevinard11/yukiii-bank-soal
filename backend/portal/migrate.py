"""Cutover satu arah. Hanya job migrasi mendapat akses ke database lama."""

import os
import secrets

import psycopg
from psycopg import sql

TABLES = ("exam_images", "exam_questions", "exams", "exam_assignments", "exam_runs")
MARKER = """CREATE TABLE IF NOT EXISTS exam_bridge (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 token text NOT NULL, ready boolean NOT NULL DEFAULT false)"""


def connect_source():
    return psycopg.connect(
        dbname="kevinside",
        user="kevinside",
        password=os.environ["SOURCE_PASSWORD"],
        autocommit=True,
    )


def provision(src):
    # PostgreSQL lokal dan K3s dibuat oleh role kevinside. Di VPS db-init yang menyiapkan role.
    if not src.execute("SELECT 1 FROM pg_roles WHERE rolname='ujian_soal'").fetchone():
        with src.transaction():
            src.execute(
                "SELECT set_config('portal.init_password',%s,true)",
                (os.environ["PGPASSWORD"],),
            )
            src.execute(
                """DO $$ BEGIN
              EXECUTE format('CREATE ROLE ujian_soal LOGIN PASSWORD %L',current_setting('portal.init_password'));
            END $$"""
            )
    if not src.execute(
        "SELECT 1 FROM pg_database WHERE datname='ujian_soal'"
    ).fetchone():
        src.execute("CREATE DATABASE ujian_soal OWNER ujian_soal")
        src.execute("REVOKE CONNECT ON DATABASE ujian_soal FROM PUBLIC")


def counts(db):
    return db.execute(
        """SELECT (SELECT count(*) FROM exam_images),
        (SELECT count(*) FROM exam_questions), (SELECT count(*) FROM exams),
        (SELECT count(*) FROM exam_assignments), (SELECT count(*) FROM exam_runs)"""
    ).fetchone()


def transfer(src, dst):
    src.execute("SET LOCAL lock_timeout='15s'")
    src.execute(
        "LOCK exam_runs, exam_assignments, exams, exam_questions, exam_images IN ACCESS EXCLUSIVE MODE"
    )
    src.execute(
        """CREATE OR REPLACE FUNCTION exam_read_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Ujian telah pindah database'; END $$"""
    )
    dst.execute(SCHEMA)
    for name in TABLES:
        table = sql.Identifier(name)
        with src.cursor().copy(sql.SQL("COPY {} TO STDOUT").format(table)) as reader:
            with dst.cursor().copy(
                sql.SQL("COPY {} FROM STDIN").format(table)
            ) as writer:
                for row in reader:
                    writer.write(row)
    if counts(src) != counts(dst):
        raise RuntimeError("Jumlah baris sumber dan tujuan berbeda")
    src.execute(
        """DO $$
      DECLARE tbl text;
      BEGIN
        FOREACH tbl IN ARRAY ARRAY['exam_images','exam_questions','exams','exam_assignments','exam_runs'] LOOP
          EXECUTE format('CREATE OR REPLACE TRIGGER exam_frozen BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION exam_read_only()', tbl);
        END LOOP;
      END $$"""
    )
    dst.execute(
        "SELECT setval(pg_get_serial_sequence('exams','id'),coalesce(max(id),0)+1,false) FROM exams"
    )
    dst.execute(
        "SELECT setval(pg_get_serial_sequence('exam_runs','id'),coalesce(max(id),0)+1,false) FROM exam_runs"
    )
    for uid, name in src.execute(
        'SELECT user_id,username FROM public."user" WHERE user_id IN (SELECT user_id FROM exam_runs)'
    ):
        dst.execute("INSERT INTO exam_names VALUES (%s,%s)", (uid, name))
    dst.execute(
        """UPDATE exam_questions SET body=body||'{"subject":"CCNA"}'::jsonb
        WHERE id ~ '^[0-9]+[.][0-9]+$' AND NOT body ? 'subject'"""
    )


def migrate():
    with connect_source() as src:
        src.execute("SELECT pg_advisory_lock(73601953)")
        if os.getenv("LOCAL_CLUSTER") == "1":
            provision(src)
        with psycopg.connect() as dst:
            src.execute(MARKER)
            dst.execute(MARKER)
            source = src.execute("SELECT token,ready FROM exam_bridge").fetchone()
            target = dst.execute("SELECT token FROM exam_bridge WHERE ready").fetchone()
            if target:
                if not source or source[0] != target[0]:
                    raise RuntimeError("Pasangan backup database berbeda")
            else:
                if source and source[1]:
                    raise RuntimeError(
                        "Database ujian hilang. Pulihkan backup yang sepasang."
                    )
                token = source[0] if source else secrets.token_hex(32)
                # Commit penguncian sumber dahulu. Jika commit tujuan gagal, ulangi dari sumber beku.
                with src.transaction():
                    transfer(src, dst)
                    src.execute(
                        "INSERT INTO exam_bridge(token) VALUES(%s) ON CONFLICT DO NOTHING",
                        (token,),
                    )
                    dst.execute(
                        "INSERT INTO exam_bridge(token,ready) VALUES(%s,true)", (token,)
                    )
                dst.commit()
            src.execute("UPDATE exam_bridge SET ready=true WHERE NOT ready")
    print("Database Ujian Soal siap")


SCHEMA = """
CREATE TABLE exam_images (
  digest text PRIMARY KEY,
  content bytea NOT NULL
);
CREATE TABLE exam_questions (
  id text PRIMARY KEY,
  body jsonb NOT NULL
);
CREATE TABLE exams (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  config jsonb NOT NULL
);
CREATE TABLE exam_assignments (
  exam bigint REFERENCES exams,
  user_id bigint,
  PRIMARY KEY (exam, user_id)
);
CREATE INDEX exam_participant ON exam_assignments(user_id);
-- Snapshot menjaga isi ujian dan nilai lama ketika admin mengedit bank soal.
CREATE TABLE exam_runs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  exam bigint NOT NULL REFERENCES exams,
  user_id bigint NOT NULL,
  deadline bigint NOT NULL,
  finished bigint,
  config jsonb NOT NULL,
  questions jsonb NOT NULL,
  answers jsonb NOT NULL DEFAULT '{}',
  marks jsonb NOT NULL DEFAULT '[]',
  grades jsonb NOT NULL DEFAULT '{}',
  score numeric(5,2)
);
CREATE INDEX exam_attempts ON exam_runs(user_id, exam, id DESC);
CREATE UNIQUE INDEX exam_in_progress ON exam_runs(user_id, exam) WHERE finished IS NULL;
CREATE TABLE exam_names(user_id bigint PRIMARY KEY, name text NOT NULL);
"""
if __name__ == "__main__":
    migrate()

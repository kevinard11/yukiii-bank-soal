"""Salin bank latihan SQLite ke portal KevInside lokal yang masih kosong."""

import base64
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys


def snapshot(root):
    # Hanya ambil soal dan konfigurasi. Akun, sesi dan riwayat SQLite tetap lokal.
    source = (root / "data/exam.db").as_uri() + "?mode=ro"
    with sqlite3.connect(source, uri=True) as db:
        db.execute("BEGIN")
        questions = [
            json.loads(row[0]) for row in db.execute("SELECT body FROM questions")
        ]
        exams = [json.loads(row[0]) for row in db.execute("SELECT config FROM exams")]
    if not questions:
        sys.exit("SQLite tidak memiliki soal.")
    folder = (root / "backend/bank/images").resolve()
    images = {}
    for q in questions:
        if not q.get("subject") and q["id"][0].isdigit():
            q["subject"] = "CCNA"
        for name in q.get("images") or []:
            path = (folder / name).resolve()
            if (
                path.parent != folder
                or path.suffix != ".png"
                or path.stat().st_size > 740000
            ):
                sys.exit("Periksa berkas diagram lokal.")
            images[name] = base64.b64encode(path.read_bytes()).decode()
    for exam in exams:
        exam.pop("id", None)
    return dict(questions=questions, exams=exams, images=images)


def receive():
    import psycopg
    from psycopg.rows import dict_row
    from portal.bank import manage

    data = json.load(sys.stdin)
    with psycopg.connect(row_factory=dict_row) as db:
        if not db.execute(
            """SELECT 1 FROM exam_bridge WHERE ready
            AND current_database()='ujian_soal' AND current_user='ujian_soal'"""
        ).fetchone():
            sys.exit("Portal belum siap.")
        db.execute("SET LOCAL lock_timeout='5s'")
        db.execute(
            "LOCK exam_runs, exam_assignments, exams, exam_questions, exam_images IN SHARE ROW EXCLUSIVE MODE"
        )
        if db.execute(
            "SELECT 1 FROM exam_questions UNION ALL SELECT 1 FROM exams LIMIT 1"
        ).fetchone():
            print("Bank atau ujian sudah ada. Tidak ada data yang diubah.")
            return
        images = {
            name: manage(db, "image", value) for name, value in data["images"].items()
        }
        questions = data["questions"]
        for q in questions:
            q["images"] = [images[name] for name in q.get("images") or []]
        for i in range(0, len(questions), 500):
            batch = questions[i : i + 500]
            if manage(db, "import", batch) != len(batch):
                sys.exit("Ada ID ganda. Impor dibatalkan.")
        for exam in data["exams"]:
            manage(db, "exam", exam)
    print(
        f"Berhasil menyalin {len(questions)} soal, {len(images)} diagram dan {len(data['exams'])} ujian."
    )


def send():
    root = Path(__file__).resolve().parents[1]
    endpoint = subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        text=True,
    ).strip()
    if not endpoint.startswith("unix://") or os.getenv("DOCKER_HOST"):
        sys.exit("Gunakan Docker lokal tanpa override DOCKER_HOST.")
    command = [
        "docker",
        "compose",
        "-f",
        str(root.parent / "kevInside/docker-compose.yml"),
        "exec",
        "-T",
        "ujian",
        "python",
        "-c",
        Path(__file__).read_text(),
        "--receive",
    ]
    subprocess.run(command, input=json.dumps(snapshot(root)).encode(), check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--receive"]:
        receive()
    else:
        send()

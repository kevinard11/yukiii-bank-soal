import tempfile, os, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(DATA_DIR=tmp.name, ADMIN_PASSWORD="temporarytest")
from backend.app.main import app, now


class TestExam(unittest.TestCase):
    def test_flow(self):
        admin = TestClient(app)
        student = TestClient(app)

        def post(client, path, code=200, **d):
            r = client.post("/api/" + path, json=d, headers={"X-Exam": "1"})
            self.assertEqual(r.status_code, code, r.text[:100])
            return r.json()

        post(admin, "login", name="admin", password="temporarytest")
        post(admin, "user", name="test", password="temporarytest")
        post(student, "login", name="test", password="temporarytest")
        post(student, "start", 403, id=1)
        post(student, "user", 403)
        post(
            admin,
            "question",
            kind="essay",
            items=[],
            active=True,
            prompt="Explain",
            key=[],
        )
        bank = post(admin, "home")["bank"]
        self.assertEqual(len(bank), 408)
        essay = bank[-1]["id"]
        ids = [bank[0]["id"], bank[1]["id"], essay]
        post(
            admin,
            "exam",
            title="Test",
            ids=ids,
            count=3,
            minutes=1,
            passing=75,
            tries=2,
            shuffle=False,
            review=False,
        )
        post(admin, "assign", name="test", exam=2, on=True)
        run = post(student, "start", id=2)
        self.assertNotIn("key", run["questions"][0])
        payload = dict(
            id=run["id"], answers={q["id"]: q["key"] for q in bank[:2]}, marks=[ids[0]]
        )
        payload["answers"][essay] = "Essay"
        post(student, "save", **payload)
        self.assertEqual(post(student, "start", id=2)["answers"], payload["answers"])
        result = post(student, "submit", **payload)
        self.assertTrue(result["pending"])
        self.assertNotIn("key", result["questions"][0])
        self.assertEqual(
            post(admin, "grade", id=run["id"], grades={essay: 1})["score"], 100
        )
        r = post(student, "start", id=2)
        with patch("backend.app.main.now", return_value=r["deadline"] + 1):
            closed = post(
                student, "save", id=r["id"], answers=payload["answers"], marks=[]
            )
            self.assertEqual(closed["answers"], {})
            self.assertTrue(closed["finished"])
            post(student, "start", 400, id=2)

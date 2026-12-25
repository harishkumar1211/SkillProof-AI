import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

temp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(temp.name) / "check.db")
os.environ.pop("SKILLPROOF_MODEL", None)
from app import TASKS, app, db, execute, run_checks
from coach import classify

FIXES = [
    """def checkout(total,coupons):
    for rate in coupons:
        total *= 1 - rate / 100
    return round(total,2)""",
    """def reorder(stock,threshold):
    return sorted([key for key in stock if stock[key]<threshold])""",
    """def dedupe(events):
    result=[]
    seen=set()
    for item in events:
        if item not in seen:
            result.append(item)
            seen.add(item)
    return result""",
    """def balances(entries):
    totals={}
    for customer,amount in entries:
        totals[customer]=totals.get(customer,0)+amount
    return totals""",
    """def peak(counts,k):
    if k<=0 or k>len(counts):
        return 0
    total=sum(counts[:k])
    best=total
    for i in range(k,len(counts)):
        total+=counts[i]-counts[i-k]
        best=max(best,total)
    return best""",
]


class Checks(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        db.dispose()
        temp.cleanup()

    def setUp(self):
        self.assertEqual(
            Path(db.url.database).resolve(), (Path(temp.name) / "check.db").resolve()
        )
        from accounts import LIMITS

        LIMITS.clear()
        for table in (
            "sessions",
            "mail_tokens",
            "user_work",
            "user_attempts",
            "user_chats",
            "accounts",
            "work",
            "attempts",
            "chats",
        ):
            execute("DELETE FROM " + table)
        self.client = app.test_client()
        self.owner = self.signup(self.client, "owner@example.com")

    def signup(self, client, email):
        r = client.post(
            "/api/auth/register",
            json={"name": "Test", "email": email, "password": "practice-test-31"},
            headers={"X-SkillProof": "1"},
        )
        self.assertEqual(r.status_code, 200, r.data)
        client.environ_base["HTTP_X_ACCOUNT"] = r.json["user"]["id"]
        return r.json

    def post(self, action, **args):
        response = self.client.post(
            "/api/SP-101/" + action, json=args, headers={"X-SkillProof": "1"}
        )
        self.assertEqual(response.status_code, 200)
        return response.json

    def test_all_assignments(self):
        for i, (key, t) in enumerate(TASKS.items()):
            with self.subTest(key=key):
                code = FIXES[i] if i < 5 else t["cases"][0][1]
                result = run_checks(key, code, True)
                self.assertEqual(len(result), 5)
                self.assertTrue(all(x["ok"] for x in result), result)
                self.assertFalse(
                    all(x["ok"] for x in run_checks(key, t["starter"], True))
                )

    def test_workflow(self):
        self.post("start")
        self.post("draft", code="test")
        self.post("start")
        self.assertEqual(
            self.client.get("/api/state").json["work"]["SP-101"]["draft"], "test"
        )
        sample = self.post("run", code=FIXES[0])
        self.assertEqual(len(sample["tests"]), 2)
        result = self.post("submit", code=FIXES[0])
        self.assertEqual(result["score"], 100)
        self.assertNotIn("input", result["tests"][-1])
        self.post("meeting", answer="The second discount uses the remaining 80.")
        self.post("chat", person="Leo", msg="Give me a hint")
        self.post("submit", code="invalid")
        state = self.client.get("/api/state").json
        work = state["work"]["SP-101"]
        self.assertEqual(work["best"], 100)
        self.assertEqual(work["solution"], FIXES[0])
        self.assertTrue(work["meeting"])
        self.assertEqual(len(state["chats"]), 1)
        self.assertNotIn("cases", state["tasks"][0])

    def test_limits(self):
        for src in [
            "import os",
            "while True: pass",
            'return open("data")',
            "return range(99999)",
        ]:
            self.assertFalse(
                any(
                    r["ok"]
                    for r in run_checks(
                        "SP-101", "def checkout(total,coupons):\n    " + src, False
                    )
                )
            )
        for src in [
            "DROP TABLE orders",
            "PRAGMA database_list",
            "SELECT * FROM sqlite_master",
        ]:
            self.assertTrue(run_checks("SP-201", src, False)[0]["error"])

    def test_coach(self):
        for message, expected in [
            ("Give me a hint", "hint"),
            ("What is the deadline?", "deadline"),
            ("Edge cases?", "edge"),
            ("Review my code", "review"),
            ("Next steps?", "next"),
            ("Why this task?", "why"),
        ]:
            self.assertEqual(classify(message), expected, message)

    def test_local_api(self):
        self.assertEqual(
            self.client.post("/api/SP-101/start", json={}).status_code, 403
        )
        self.assertEqual(
            self.client.get(
                "/api/state", headers={"Host": "notlocal.example"}
            ).status_code,
            400,
        )

    @patch("coach.MODEL", "simulated")
    @patch("coach.urlopen", side_effect=OSError)
    def test_fallback(self, mock):
        self.assertEqual(
            self.post("chat", person="Zoe", msg="Edge cases?")["source"],
            "Offline coach",
        )

    def auth(self, client, path, **data):
        return client.post("/api/" + path, json=data, headers={"X-SkillProof": "1"})

    def test_isolation(self):
        self.post("start")
        self.post("chat", person="Leo", msg="Give me a hint")
        self.post("submit", code=FIXES[0])
        self.post("meeting", answer="Use a remaining balance of 80.")
        other = app.test_client()
        self.assertEqual(other.get("/api/state").status_code, 401)
        self.assertEqual(self.auth(other, "SP-101/start").status_code, 401)
        account = self.signup(other, "learner@example.com")
        self.assertFalse(account["user"]["admin"])
        self.assertTrue(self.owner["user"]["admin"])
        self.assertEqual(other.get("/api/admin").status_code, 403)
        self.assertEqual(
            other.get(
                "/api/state", headers={"X-Account": self.owner["user"]["id"]}
            ).status_code,
            401,
        )
        state = other.get("/api/state").json
        self.assertFalse(state["work"] or state["attempts"] or state["chats"])
        self.assertEqual(self.auth(other, "SP-101/start").status_code, 200)
        self.auth(other, "SP-101/draft", code="New draft")
        self.assertEqual(
            self.client.get("/api/state").json["work"]["SP-101"]["draft"], FIXES[0]
        )
        self.assertEqual(
            other.get("/api/state").json["work"]["SP-101"]["draft"], "New draft"
        )
        members = self.client.get("/api/admin").json["members"]
        self.assertEqual(len(members), 2)
        self.assertFalse(any("password_hash" in m or "draft" in m for m in members))
        self.assertEqual(sum(m["completed"] for m in members), 1)

    def test_login_logout(self):
        form = {"email": "OWNER@EXAMPLE.COM", "password": "practice-test-31"}
        client = app.test_client()
        self.assertEqual(
            self.auth(client, "auth/register", name="Another", **form).status_code, 409
        )
        self.assertEqual(
            self.auth(
                client, "auth/login", email=form["email"], password="wrong"
            ).status_code,
            403,
        )
        self.assertEqual(self.auth(client, "auth/login", **form).status_code, 200)
        cookie = client.get_cookie("skillproof_session")
        self.assertTrue(cookie.http_only)
        client.environ_base["HTTP_X_ACCOUNT"] = self.owner["user"]["id"]
        self.assertEqual(self.auth(client, "account/logout").status_code, 200)
        client.set_cookie("skillproof_session", cookie.value)
        self.assertEqual(client.get("/api/state").status_code, 401)

    def test_recovery(self):
        client = app.test_client()
        form = {"email": "owner@example.com", "password": "a brand new passphrase"}
        self.assertEqual(
            self.auth(client, "auth/reset", code="bad", **form).status_code, 400
        )
        key = self.owner["recovery"]
        response = self.auth(client, "auth/reset", code=key, **form)
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.json["recovery"], key)
        self.assertEqual(self.client.get("/api/state").status_code, 401)
        self.assertEqual(
            self.auth(client, "auth/reset", code=key, **form).status_code, 400
        )
        self.assertEqual(self.auth(client, "auth/login", **form).status_code, 200)

    @patch.dict(app.config, {"MAIL_ENABLED": True})
    @patch("accounts.send_code")
    def test_email_codes(self, mail):
        client = app.test_client()
        email = "owner@example.com"
        self.auth(client, "auth/forgot", email=email)
        mail.assert_not_called()
        self.assertEqual(self.auth(self.client, "account/send").status_code, 200)
        code = mail.call_args.args[2]
        self.assertEqual(
            self.auth(self.client, "account/verify", code=code).status_code, 200
        )
        self.assertTrue(self.client.get("/api/identity").json["user"]["verified"])
        self.assertEqual(
            self.auth(self.client, "account/verify", code=code).status_code, 400
        )
        self.auth(client, "auth/forgot", email=email)
        form = {
            "email": email,
            "password": "A nice long phrase",
            "code": mail.call_args.args[2],
        }
        self.assertEqual(self.auth(client, "auth/reset", **form).status_code, 200)
        self.assertEqual(self.auth(client, "auth/reset", **form).status_code, 400)
        self.assertEqual(self.client.get("/api/state").status_code, 401)
        self.assertEqual(self.auth(client, "auth/login", **form).status_code, 200)
        client.environ_base["HTTP_X_ACCOUNT"] = self.owner["user"]["id"]
        self.auth(client, "account/send")
        execute("UPDATE mail_tokens SET expires=0")
        self.assertEqual(
            self.auth(
                client, "account/verify", code=mail.call_args.args[2]
            ).status_code,
            400,
        )

    @patch.dict(app.config, {"GOOGLE_CLIENT": "demo"})
    @patch("accounts.verify_google")
    def test_google_adapter(self, google):
        client = app.test_client()
        claims = {"email": "owner@example.com", "sub": "123", "email_verified": True}
        google.return_value = claims
        self.assertEqual(
            self.auth(client, "auth/google", credential="mock").status_code, 409
        )
        claims["email"] = "student@example.com"
        claims["email_verified"] = False
        self.assertEqual(
            self.auth(client, "auth/google", credential="mock").status_code, 403
        )
        claims["email_verified"] = True
        user = self.auth(client, "auth/google", credential="mock").json["user"]
        self.assertTrue(user["verified"] and user["google"])
        self.assertFalse(user["admin"])
        again = self.auth(app.test_client(), "auth/google", credential="mock")
        self.assertEqual(again.json["user"]["id"], user["id"])
        google.assert_called_with("mock", "demo")

    def test_legacy_import(self):
        execute("DELETE FROM sessions")
        execute("DELETE FROM accounts")
        execute(
            "INSERT INTO work(id,started,draft,best) VALUES('SP-101',10,'original draft',40)"
        )
        client = app.test_client()
        form = {
            "name": "Local owner",
            "email": "admin@example.com",
            "password": "New local password",
        }
        self.assertTrue(client.get("/api/identity").json["legacy"])
        self.assertEqual(self.auth(client, "auth/register", **form).status_code, 400)
        owner = self.auth(
            client, "auth/register", importCode=app.config["IMPORT_CODE"], **form
        ).json["user"]
        client.environ_base["HTTP_X_ACCOUNT"] = owner["id"]
        self.assertEqual(
            client.get("/api/state").json["work"]["SP-101"]["draft"], "original draft"
        )
        other = app.test_client()
        self.signup(other, "new@example.org")
        self.assertEqual(other.get("/api/state").json["work"], {})


if __name__ == "__main__":
    unittest.main()

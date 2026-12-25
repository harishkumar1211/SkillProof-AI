"""Local multi-account SkillProof API. Keep this service on loopback."""

import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from flask import Flask, abort, g, jsonify, request
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

import accounts
from coach import MODEL, inspect_submission, respond
from missions import TASKS

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=50000, TRUSTED_HOSTS=["localhost", "127.0.0.1"])
db = create_engine(
    os.getenv("DATABASE_URL")
    or URL.create("sqlite", database=str(ROOT / "progress.sqlite3"))
)
with db.begin() as con:
    con.execute(
        text(
            "CREATE TABLE IF NOT EXISTS work (id TEXT PRIMARY KEY, started BIGINT, draft TEXT, best INTEGER, solution TEXT, report TEXT, meeting TEXT, completed BIGINT)"
        )
    )
    con.execute(
        text(
            "CREATE TABLE IF NOT EXISTS attempts (id TEXT, stamp BIGINT, score INTEGER, report TEXT, code TEXT)"
        )
    )
    con.execute(
        text(
            "CREATE TABLE IF NOT EXISTS chats (id TEXT, person TEXT, stamp BIGINT, msg TEXT, reply TEXT, source TEXT)"
        )
    )


def now():
    return int(time.time() * 1000)


def rows(sql, **args):
    with db.connect() as c:
        return [dict(r) for r in c.execute(text(sql), args).mappings()]


def execute(sql, **args):
    with db.begin() as c:
        c.execute(text(sql), args)


@app.before_request
def local_only():
    if request.routing_exception is not None:
        raise request.routing_exception
    if request.method == "POST":
        if not request.is_json or request.headers.get("X-SkillProof") != "1":
            abort(403)
        origin = request.headers.get("Origin")
        if origin and origin != request.host_url.rstrip("/"):
            abort(403)


accounts.install(app, db)


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/state")
def state():
    return jsonify(
        tasks=[
            {k: v for k, v in t.items() if k not in ("cases", "rubric")}
            for t in TASKS.values()
        ],
        work={
            w["id"]: w
            for w in rows("SELECT * FROM user_work WHERE uid=:uid", uid=g.uid)
        },
        attempts=rows(
            "SELECT id,stamp,score,report FROM user_attempts WHERE uid=:uid ORDER BY stamp DESC",
            uid=g.uid,
        ),
        chats=rows("SELECT * FROM user_chats WHERE uid=:uid ORDER BY stamp", uid=g.uid),
        model=MODEL,
    )


def field(name, limit):
    value = request.json.get(name)
    if not isinstance(value, str) or len(value) > limit or "\0" in value:
        abort(400)
    return value


def run_checks(key, code, submit):
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "grader.py")],
        input=json.dumps([key, code, submit]),
        capture_output=True,
        check=False,
        text=True,
        cwd=ROOT,
        timeout=4,
    )
    if result.returncode:
        raise ValueError()
    return json.loads(result.stdout)


@app.post("/api/<key>/<action>")
def api(key, action):
    if key not in TASKS or not isinstance(request.json, dict):
        abort(400)
    t = TASKS[key]
    stamp = now()
    if action == "start":
        execute(
            "INSERT INTO user_work(uid,id,started,draft,best) VALUES(:uid,:k,:s,:d,0) ON CONFLICT(uid,id) DO NOTHING",
            uid=g.uid,
            k=key,
            s=stamp,
            d=t["starter"],
        )
        return jsonify(ok=True)
    w = rows("SELECT * FROM user_work WHERE id=:k AND uid=:uid", uid=g.uid, k=key)
    if action == "chat":
        person = field("person", 10)
        msg = field("msg", 1200).strip()
        if not msg or person not in ["Maya", "Leo", "Zoe"]:
            abort(400)
        history = []
        for m in reversed(
            rows(
                "SELECT * FROM user_chats WHERE uid=:uid AND id=:k AND person=:p ORDER BY stamp DESC LIMIT 3",
                uid=g.uid,
                k=key,
                p=person,
            )
        ):
            history.extend(
                [
                    {"role": "user", "content": m["msg"]},
                    {"role": "assistant", "content": m["reply"]},
                ]
            )
        current = w[0] if w else {}
        reply, source = respond(
            t,
            person,
            msg,
            current.get("draft", ""),
            current.get("report") or "",
            history,
            action,
        )
        execute(
            "INSERT INTO user_chats VALUES(:uid,:k,:p,:s,:m,:r,:a)",
            uid=g.uid,
            k=key,
            p=person,
            s=stamp,
            m=msg,
            r=reply,
            a=source,
        )
        return jsonify(reply=reply, source=source)
    if not w:
        abort(409)
    if action == "meeting":
        answer = field("answer", 2000).strip()
        if w[0]["best"] != 100 or len(answer) < 10:
            abort(400)
        reply, source = respond(
            t, "Maya", answer, w[0]["solution"], w[0]["report"], [], action
        )
        item = {"answer": answer, "feedback": reply, "source": source}
        execute(
            "UPDATE user_work SET meeting=:m WHERE id=:k AND uid=:uid",
            uid=g.uid,
            m=json.dumps(item),
            k=key,
        )
        return jsonify(item)
    if action not in ("draft", "run", "submit"):
        abort(404)
    code = field("code", 6000)
    execute(
        "UPDATE user_work SET draft=:d WHERE id=:k AND uid=:uid",
        uid=g.uid,
        d=code,
        k=key,
    )
    if action == "draft":
        return jsonify(ok=True)
    submit = action == "submit"
    try:
        tests = run_checks(key, code, submit)
    except (subprocess.TimeoutExpired, ValueError):
        return jsonify(
            error="The checker reached its time or memory limit. Simplify the solution and try again."
        ), 422
    n = sum(r["ok"] for r in tests)
    score = n * 100 // len(tests)
    report = f"{n}/{len(tests)} checks passed. "
    if score == 100:
        report += (
            ("Ready for stand-up. " + t["question"])
            if submit
            else "Submit to run the three hidden checks."
        )
    elif tests[0].get("error"):
        report += "Check the syntax and supported operations in the editor guide."
    elif n >= 2 and all(r["ok"] for r in tests[:2]):
        report += t["edge"]
    else:
        report += t["hint"]
    note = inspect_submission(t, code, score == 100)
    if note:
        report += " " + note
    feedback, source = report, "Test runner"
    if submit:
        with db.begin() as c:
            c.execute(
                text("INSERT INTO user_attempts VALUES (:uid,:k,:s,:n,:r,:d)"),
                {
                    "uid": g.uid,
                    "k": key,
                    "s": stamp,
                    "n": score,
                    "r": report,
                    "d": code,
                },
            )
            c.execute(
                text("""UPDATE user_work SET best=CASE WHEN best<:n THEN :n ELSE best END, report=:r,
                       solution=CASE WHEN :n=100 THEN :d ELSE solution END,
                       completed=CASE WHEN :n=100 THEN coalesce(completed,:s) ELSE completed END WHERE uid=:uid AND id=:k"""),
                {
                    "uid": g.uid,
                    "n": score,
                    "k": key,
                    "s": stamp,
                    "r": report,
                    "d": code,
                },
            )
        feedback, source = respond(
            t, "Leo", "Review this submission.", code, report, [], "review"
        )
    return jsonify(
        tests=tests, score=score, feedback=feedback, source=source, submit=submit
    )


if __name__ == "__main__":
    from waitress import serve

    port = int(os.getenv("PORT", "5050"))
    host = "localhost" if app.config["GOOGLE_CLIENT"] else "127.0.0.1"
    url = f"http://{host}:{port}"
    print("SkillProof AI is running at " + url, flush=True)
    if "--open" in sys.argv:
        threading.Timer(1, webbrowser.open, args=[url]).start()
    serve(app, host="127.0.0.1", port=port, threads=6)

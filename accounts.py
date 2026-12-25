"""Loopback account service for SkillProof. All identity decisions happen here."""

import hashlib
import os
import re
import secrets
import smtplib
import ssl
import threading
import time
from collections import defaultdict, deque
from email.message import EmailMessage

from flask import abort, g, jsonify, request
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

COOKIE = "skillproof_session"
WINDOW = 8 * 3600
LOCK = threading.RLock()
LIMITS = defaultdict(deque)
DUMMY = generate_password_hash(secrets.token_urlsafe(24))

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS accounts (
    uid TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
    password_hash TEXT, recovery_hash TEXT, google_sub TEXT UNIQUE,
    verified INTEGER NOT NULL, is_admin INTEGER NOT NULL, created BIGINT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY,uid TEXT REFERENCES accounts(uid) ON DELETE CASCADE, expires BIGINT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS mail_tokens (uid TEXT REFERENCES accounts(uid) ON DELETE CASCADE, purpose TEXT, digest TEXT, expires BIGINT, PRIMARY KEY(uid,purpose))",
    "CREATE TABLE IF NOT EXISTS user_work (uid TEXT REFERENCES accounts(uid), id TEXT, started BIGINT, draft TEXT, best INTEGER, solution TEXT, report TEXT, meeting TEXT, completed BIGINT, PRIMARY KEY(uid,id))",
    "CREATE TABLE IF NOT EXISTS user_attempts (uid TEXT REFERENCES accounts(uid), id TEXT, stamp BIGINT, score INTEGER, report TEXT, code TEXT)",
    "CREATE TABLE IF NOT EXISTS user_chats (uid TEXT REFERENCES accounts(uid), id TEXT, person TEXT, stamp BIGINT, msg TEXT, reply TEXT, source TEXT)",
    "CREATE INDEX IF NOT EXISTS attempt_owner ON user_attempts(uid,stamp)",
    "CREATE INDEX IF NOT EXISTS chat_owner ON user_chats(uid,id,stamp)",
]


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def now():
    return int(time.time())


def public(user):
    if user is None:
        return None
    return {
        "id": user["uid"],
        "name": user["name"],
        "email": user["email"],
        "admin": bool(user["is_admin"]),
        "verified": bool(user["verified"]),
        "google": bool(user["google_sub"]),
    }


def fail(msg, status=400):
    response = jsonify(error=msg)
    response.status_code = status
    abort(response)


def field(name, limit=254):
    value = request.json.get(name, "")
    if (
        not isinstance(value, str)
        or len(value) > limit
        or any(ord(x) < 32 for x in value)
    ):
        fail("Invalid field. Please check the form.")
    return value if name == "password" else value.strip()


def email_address(value):
    value = value.strip().lower()
    if (
        not re.fullmatch(r"[a-z0-9._%+'-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+", value)
        or len(value) > 254
    ):
        fail("Enter a valid email address.")
    return value


def new_password():
    value = field("password", 128)
    if len(value) < 12 or not value.strip():
        fail("Choose a password with 12 to 128 characters.")
    return generate_password_hash(value, method="scrypt:32768:8:1")


def limit(label, n):
    with LOCK:
        q = LIMITS[label]
        while q and q[0] < now() - 300:
            q.popleft()
        if len(q) >= n:
            fail("Too many attempts. Try again in five minutes.", 429)
        q.append(now())


def send_code(email, purpose, token):
    host = os.environ["SP_SMTP_HOST"]
    port = int(os.getenv("SP_SMTP_PORT", "465"))
    msg = EmailMessage()
    msg["From"] = os.environ["SP_SMTP_FROM"]
    msg["To"] = email
    msg["Subject"] = "SkillProof AI — " + (
        "Verify your email" if purpose == "verify" else "Reset your password"
    )
    msg.set_content(
        f"Enter this one-time code in SkillProof AI within 15 minutes.\n\n{token}\n\nIgnore this message if you did not request it. Never share this code."
    )
    context = ssl.create_default_context()
    conn = (
        smtplib.SMTP_SSL(host, port, timeout=10, context=context)
        if port == 465
        else smtplib.SMTP(host, port, timeout=10)
    )
    with conn:
        if port != 465:
            conn.starttls(context=context)
        if os.getenv("SP_SMTP_USER"):
            conn.login(os.environ["SP_SMTP_USER"], os.environ["SP_SMTP_PASSWORD"])
        conn.send_message(msg)


def verify_google(token, client_id):
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import Request
    from google.oauth2.id_token import verify_oauth2_token

    try:
        return verify_oauth2_token(token, Request(), client_id)
    except GoogleAuthError as exc:
        raise ValueError("Google verification failed.") from exc


def install(app, db):
    def one(sql, **kwargs):
        with db.connect() as c:
            return c.execute(text(sql), kwargs).mappings().first()

    with db.begin() as c:
        for stmt in SCHEMA:
            c.execute(text(stmt))
    app.config.update(
        MAIL_ENABLED=bool(os.getenv("SP_SMTP_HOST") and os.getenv("SP_SMTP_FROM")),
        GOOGLE_CLIENT=os.getenv("SP_GOOGLE_CLIENT_ID", ""),
        IMPORT_CODE=secrets.token_urlsafe(9),
    )

    def initial():
        return not one("SELECT uid FROM accounts LIMIT 1")

    def needs_code():
        return initial() and any(
            one("SELECT id FROM " + table + " LIMIT 1")
            for table in ("work", "attempts", "chats")
        )

    if needs_code():
        print(
            "Previous workspace found. Your private import code is "
            + app.config["IMPORT_CODE"],
            flush=True,
        )

    @app.after_request
    def headers(r):
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["X-Frame-Options"] = "DENY"
        r.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/"):
            r.headers["Cache-Control"] = "no-store"
        return r

    @app.before_request
    def guard():
        if not request.path.startswith("/api/"):
            return
        if request.method == "POST" and not isinstance(request.json, dict):
            fail("Invalid form.")
        g.sid = digest(request.cookies.get(COOKIE, ""))
        g.user = one(
            """SELECT a.* FROM sessions s JOIN accounts a ON s.uid=a.uid
                    WHERE s.digest=:d AND s.expires>:ts""",
            d=g.sid,
            ts=now(),
        )
        if request.endpoint in {"identity", "auth"}:
            return
        if not g.user:
            fail("Sign in to continue.", 401)
        g.uid = g.user["uid"]
        if request.headers.get("X-Account") != g.uid:
            fail("Account changed. Reopen this tab.", 401)

    @app.get("/api/identity")
    def identity():
        return jsonify(
            user=public(g.user),
            first=initial(),
            legacy=needs_code(),
            google=app.config["GOOGLE_CLIENT"],
            mail=app.config["MAIL_ENABLED"],
        )

    def login(user, key=None):
        sid = secrets.token_urlsafe(32)
        with db.begin() as c:
            c.execute(
                text("DELETE FROM sessions WHERE expires<=:ts OR digest=:old"),
                {"ts": now(), "old": g.sid},
            )
            c.execute(
                text("INSERT INTO sessions VALUES(:d,:uid,:exp)"),
                {"d": digest(sid), "uid": user["uid"], "exp": now() + WINDOW},
            )
        response = jsonify(user=public(user), recovery=key)
        response.set_cookie(
            COOKIE,
            sid,
            httponly=True,
            samesite="Strict",
            secure=request.is_secure,
            path="/",
        )
        return response

    def register(email, name, password=None, subject=None):
        if not name or len(name) > 36:
            fail("Enter a display name up to 36 characters.")
        uid = secrets.token_hex(16)
        key = secrets.token_urlsafe(24) if password else None
        with LOCK:
            first = initial()
            if first and subject:
                fail("Set up the administrator account first.")
            if needs_code() and not secrets.compare_digest(
                field("importCode", 50).encode(), app.config["IMPORT_CODE"].encode()
            ):
                fail("Enter the import code shown in the launcher window.")
            try:
                with db.begin() as c:
                    c.execute(
                        text(
                            """INSERT INTO accounts VALUES(:uid,:email,:name,:pwd,:key,:sub,:verified,:admin,:created)"""
                        ),
                        {
                            "uid": uid,
                            "email": email,
                            "name": name,
                            "pwd": password,
                            "key": digest(key) if key else None,
                            "sub": subject,
                            "verified": int(bool(subject)),
                            "admin": int(first),
                            "created": now(),
                        },
                    )
                    if first:
                        for table in ("work", "attempts", "chats"):
                            c.execute(
                                text(
                                    f"INSERT INTO user_{table} SELECT :owner, legacy.* FROM {table} legacy"
                                ),
                                {"owner": uid},
                            )
            except IntegrityError:
                fail(
                    "This email is already registered. Use your original sign-in method.",
                    409,
                )
        return login(one("SELECT * FROM accounts WHERE uid=:uid", uid=uid), key)

    def issue(user, purpose):
        if not app.config["MAIL_ENABLED"]:
            fail("Email delivery is not configured. Use your recovery key.")
        limit(("send", user["uid"]), 3)
        token = secrets.token_hex(12)
        with db.begin() as c:
            c.execute(
                text("""INSERT INTO mail_tokens VALUES(:uid,:p,:d,:e)
            ON CONFLICT(uid,purpose) DO UPDATE SET digest=:d, expires=:e"""),
                {
                    "uid": user["uid"],
                    "p": purpose,
                    "d": digest(token),
                    "e": now() + 900,
                },
            )
        try:
            send_code(user["email"], purpose, token)
        except (OSError, ValueError, KeyError, smtplib.SMTPException):
            fail(
                "Email delivery failed. Check the SMTP configuration or use your recovery key.",
                503,
            )

    def consume(c, uid, purpose, code):
        return (
            c.execute(
                text(
                    """DELETE FROM mail_tokens WHERE uid=:u AND purpose=:p AND digest=:d AND expires>:ts"""
                ),
                {"u": uid, "p": purpose, "d": digest(code), "ts": now()},
            ).rowcount
            == 1
        )

    @app.post("/api/auth/<action>")
    def auth(action):
        if g.user:
            fail("Already signed in. Reload this tab.", 409)
        limit(("auth", request.remote_addr), 60)
        if action == "google":
            client = app.config["GOOGLE_CLIENT"]
            if not client or initial():
                fail("Google sign-in is unavailable.")
            token = field("credential", 8192)
            try:
                claims = verify_google(token, client)
            except (ValueError, ImportError, OSError):
                fail(
                    "Could not verify Google sign-in. Check the client ID and network.",
                    403,
                )
            if not claims.get("sub") or claims.get("email_verified") is not True:
                fail("Use a verified Google email.", 403)
            user = one("SELECT * FROM accounts WHERE google_sub=:s", s=claims["sub"])
            if user:
                return login(user)
            email = email_address(claims.get("email", ""))
            return register(
                email,
                (claims.get("name") or email.split("@")[0])[:36],
                subject=claims["sub"],
            )
        email = email_address(field("email"))
        limit((action, email), 10)
        if action == "register":
            return register(email, field("name", 36), new_password())
        user = one("SELECT * FROM accounts WHERE email=:email", email=email)
        if action == "login":
            with LOCK:
                valid = check_password_hash(
                    user["password_hash"] if user and user["password_hash"] else DUMMY,
                    field("password", 128),
                )
                if not valid or not user or not user["password_hash"]:
                    fail("Email or password is incorrect.", 403)
                current = one("SELECT * FROM accounts WHERE email=:e", e=email)
                if current["password_hash"] != user["password_hash"]:
                    fail("Please sign in again.", 403)
                return login(current)
        if action == "forgot":
            if user and user["verified"] and user["password_hash"]:
                issue(user, "reset")
            return jsonify(ok=True)
        if action == "reset":
            code = field("code", 128)
            password = new_password()
            key = secrets.token_urlsafe(24)
            if not user or not user["password_hash"]:
                fail("Invalid or expired reset code.")
            uid = user["uid"]
            with LOCK, db.begin() as c:
                matched = c.execute(
                    text(
                        "UPDATE accounts SET recovery_hash=NULL WHERE uid=:u AND recovery_hash=:d"
                    ),
                    {"u": uid, "d": digest(code)},
                ).rowcount
                if not matched and not consume(c, uid, "reset", code):
                    fail("Invalid or expired reset code.")
                c.execute(
                    text(
                        "UPDATE accounts SET password_hash=:pwd,recovery_hash=:d WHERE uid=:u"
                    ),
                    {"u": uid, "pwd": password, "d": digest(key)},
                )
                c.execute(text("DELETE FROM sessions WHERE uid=:u"), {"u": uid})
                c.execute(text("DELETE FROM mail_tokens WHERE uid=:u"), {"u": uid})
            return jsonify(recovery=key)
        abort(404)

    @app.post("/api/account/<action>")
    def account(action):
        if action == "logout":
            with db.begin() as c:
                c.execute(text("DELETE FROM sessions WHERE digest=:d"), {"d": g.sid})
            response = jsonify(ok=True)
            response.delete_cookie(COOKIE, path="/")
            return response
        if action == "send":
            issue(g.user, "verify")
        elif action == "verify":
            limit(("verify", g.uid), 10)
            with db.begin() as c:
                if not consume(c, g.uid, "verify", field("code", 128)):
                    fail("Invalid or expired verification code.")
                c.execute(
                    text("UPDATE accounts SET verified=1 WHERE uid=:u"), {"u": g.uid}
                )
        elif action == "profile":
            name = field("name", 36)
            if not name:
                fail("Please enter a name.")
            with db.begin() as c:
                c.execute(
                    text("UPDATE accounts SET name=:name WHERE uid=:u"),
                    {"name": name, "u": g.uid},
                )
        else:
            abort(404)
        return jsonify(ok=True)

    @app.get("/api/admin")
    def admin():
        if not g.user["is_admin"]:
            fail("Administrator access required.", 403)
        with db.connect() as c:
            members = c.execute(
                text("""SELECT name,email,verified,is_admin,created,
              (SELECT count(*) FROM user_work w WHERE w.uid=a.uid AND completed IS NOT NULL) AS completed,
              (SELECT count(*) FROM user_attempts p WHERE p.uid=a.uid) AS attempts
              FROM accounts a ORDER BY created,name""")
            ).mappings()
            return jsonify(members=[dict(m) for m in members])

"""Logins for the control room and hospital desks. The public pages need none.

Passwords are kept only as salted PBKDF2 hashes. No password is built in: the first run
makes one and writes it to a local file that is never committed or zipped.
"""
import hashlib
import hmac
import secrets
import threading
import time
from pathlib import Path

ROLES = ("state", "district", "dispatcher", "hospital")
STAFF = ("state", "district", "dispatcher")
ROUNDS = 200_000
MIN_LENGTH = 8
SESSION_SECONDS = 12 * 3600
TRIES, LOCK_SECONDS = 5, 300
FIRST_LOGIN = "first_login.txt"


class AuthError(Exception):
    pass


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ROUNDS)


class Auth:
    def __init__(self, store, clock=time.time):
        self.store, self.clock = store, clock
        self.sessions, self.failures = {}, {}
        self.lock = threading.Lock()

    def create(self, username, password, role, district="", hospital_id=""):
        username = username.strip()
        if role not in ROLES:
            raise AuthError(f"a role is one of: {', '.join(ROLES)}")
        if role == "district" and not district:
            raise AuthError("a district controller needs a district")
        if role == "hospital" and not hospital_id:
            raise AuthError("a hospital operator needs a hospital id")
        if not username:
            raise AuthError("a login needs a name")
        if len(password) < MIN_LENGTH:
            raise AuthError(f"a password needs {MIN_LENGTH} characters or more")
        if self.store.user(username):
            raise AuthError(f"'{username}' already exists")
        salt = secrets.token_bytes(16)
        self.store.add_user(username, role, district, hospital_id, salt, _hash(password, salt))

    def login(self, username, password, client):
        """A session token. The same message whether the name or the password is wrong."""
        now, key = self.clock(), (client, username)
        with self.lock:
            failed = [t for t in self.failures.get(key, []) if now - t < LOCK_SECONDS]
            if len(failed) >= TRIES:
                raise AuthError("Too many tries. Wait five minutes.")
        user = self.store.user(username)
        digest = _hash(password, user["salt"] if user else b"no such user")
        with self.lock:
            if not user or not hmac.compare_digest(digest, user["hash"]):
                self.failures[key] = [*failed, now]
                raise AuthError("Wrong name or password.")
            self.failures.pop(key, None)
            token = secrets.token_urlsafe(32)
            self.sessions[token] = (now + SESSION_SECONDS, {
                k: user[k] for k in ("username", "role", "district", "hospital_id")})
            return token

    def session(self, token):
        with self.lock:
            found = self.sessions.get(token)
            if not found or found[0] < self.clock():
                self.sessions.pop(token, None)
                return None
            return dict(found[1])

    def logout(self, token):
        with self.lock:
            self.sessions.pop(token, None)

    def first_run(self, folder):
        """Make the first state-controller login. None if somebody can already sign in."""
        if self.store.users():
            return None
        password = secrets.token_urlsafe(9)
        self.create("control", password, "state")
        path = Path(folder) / FIRST_LOGIN
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"name: control\npassword: {password}\n"
                        "Made on first run. Delete this file once you have noted it.\n",
                        encoding="utf-8")
        return path

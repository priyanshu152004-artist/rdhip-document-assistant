"""Password hashing (PBKDF2-SHA256, standard library) and JWT bearer tokens."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from dataclasses import dataclass, field

import jwt

from . import config, db

ITERATIONS = 200_000


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITERATIONS)
    return f"pbkdf2${ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, it, salt, dk = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), base64.b64decode(salt), int(it))
        return hmac.compare_digest(calc, base64.b64decode(dk))
    except Exception:
        return False


@dataclass
class User:
    id: int
    username: str
    display_name: str
    role: str
    packages: list[str] = field(default_factory=list)

    @property
    def sees_everything(self) -> bool:
        return self.role in ("admin", "head_office")

    def to_dict(self):
        return {"id": self.id, "username": self.username, "display_name": self.display_name,
                "role": self.role, "packages": self.packages}


def load_user(user_id: int) -> User | None:
    with db.session() as conn:
        r = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not r:
            return None
        pk = [x["package"] for x in conn.execute("SELECT package FROM user_packages WHERE user_id=? ORDER BY package", (user_id,))]
        return User(r["id"], r["username"], r["display_name"], r["role"], pk)


def login(username: str, password: str) -> tuple[str, User] | None:
    with db.session() as conn:
        r = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not r or not verify_password(password, r["password_hash"]):
        return None
    user = load_user(r["id"])
    token = jwt.encode({"sub": str(user.id), "exp": int(time.time()) + config.JWT_HOURS * 3600},
                       config.JWT_SECRET, algorithm="HS256")
    return token, user


def user_from_token(token: str) -> User | None:
    try:
        data = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
        return load_user(int(data["sub"]))
    except Exception:
        return None

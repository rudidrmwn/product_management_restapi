import hashlib
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from .database import get_db
from .models import Token, User, now

USER_TYPE = "App\\Models\\User"  # nilai morph yang dipakai Sanctum
bearer = HTTPBearer(auto_error=False)


class APIError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


def _bytes(password: str) -> bytes:
    return password.encode()[:72]  # batas bcrypt, sama seperti PHP


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bytes(password), bcrypt.gensalt(12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(_bytes(password), hashed.encode())


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


JWT_SECRET = os.getenv("JWT_SECRET", "")
if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET wajib diisi, minimal 32 karakter")
ACCESS_TTL = timedelta(minutes=int(os.getenv("JWT_ACCESS_MINUTES", "30")))
REFRESH_TTL = timedelta(days=int(os.getenv("JWT_REFRESH_DAYS", "7")))


def _encode(user_id: int, session_id: int, kind: str, ttl: timedelta, jti: str) -> str:
    issued = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "sid": session_id, "type": kind, "jti": jti,
              "iat": issued, "exp": issued + ttl}
    return jwt.encode(claims, JWT_SECRET, algorithm="HS256")


def decode_token(token: str, kind: str) -> dict:
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=["HS256"],
                            options={"require": ["sub", "sid", "type", "jti", "exp"]})
    except jwt.InvalidTokenError:
        raise APIError(401, "Unauthenticated.")
    if claims["type"] != kind:
        raise APIError(401, "Unauthenticated.")
    return claims


def token_pair(user_id: int, session_id: int, jti: str) -> dict:
    return {
        "authentication_token": _encode(user_id, session_id, "access", ACCESS_TTL,
                                        secrets.token_hex(16)),
        "refresh_token": _encode(user_id, session_id, "refresh", REFRESH_TTL, jti),
    }


def create_session(db: Session, user: User) -> dict:
    jti = secrets.token_hex(16)
    row = Token(tokenable_type=USER_TYPE, tokenable_id=user.id, name="jwt",
                token=_sha(jti), expires_at=now() + REFRESH_TTL)
    db.add(row)
    db.flush()
    return token_pair(user.id, row.id, jti)


def rotate_session(db: Session, refresh_token: str) -> dict:
    """Refresh token hanya bisa dipakai sekali."""
    claims = decode_token(refresh_token, "refresh")
    jti = secrets.token_hex(16)
    result = db.execute(update(Token).where(
        Token.id == claims["sid"], Token.token == _sha(claims["jti"]),
        Token.tokenable_type == USER_TYPE, Token.tokenable_id == int(claims["sub"]),
    ).values(token=_sha(jti), expires_at=now() + REFRESH_TTL, updated_at=now()))
    if result.rowcount != 1:
        raise APIError(401, "Unauthenticated.")
    db.commit()
    return token_pair(int(claims["sub"]), claims["sid"], jti)


def revoke_tokens(db: Session, user: User):
    db.execute(delete(Token).where(Token.tokenable_type == USER_TYPE,
                                   Token.tokenable_id == user.id))


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if not cred:
        raise APIError(401, "Unauthenticated.")
    claims = decode_token(cred.credentials, "access")
    row = db.get(Token, claims["sid"])  # hilang setelah logout atau login ulang
    if not row or row.tokenable_type != USER_TYPE or row.tokenable_id != int(claims["sub"]):
        raise APIError(401, "Unauthenticated.")
    user = db.get(User, row.tokenable_id)
    if not user:
        raise APIError(401, "Unauthenticated.")
    return user


class RateLimiter:
    """Fixed window di memori (cukup untuk 1 proses)."""

    def __init__(self, limit: int, seconds: int, message: str):
        self.limit, self.seconds, self.message = limit, seconds, message
        self.hits: dict[str, tuple[int, float]] = {}
        self.lock = threading.Lock()

    def hit(self, key: str):
        with self.lock:
            t = time.monotonic()
            self.hits = {k: v for k, v in self.hits.items() if v[1] > t}
            count, reset = self.hits.get(key, (0, t + self.seconds))
            if count >= self.limit:
                raise APIError(429, self.message)
            self.hits[key] = (count + 1, reset)


WRITE_SECONDS = int(os.getenv("WRITE_LIMIT_SECONDS", "5"))
auth_limiter = RateLimiter(3, 60, "Too many attempts. Please try again after 60 seconds.")
write_limiter = RateLimiter(1, WRITE_SECONDS,
    f"Too many requests. Please wait {WRITE_SECONDS} seconds before trying again.")


refresh_limiter = RateLimiter(10, 60, "Too many attempts. Please try again after 60 seconds.")


def throttle_refresh(request: Request):
    refresh_limiter.hit(request.client.host)


def throttle_auth(request: Request):
    auth_limiter.hit(request.client.host)


def write_user(user: User = Depends(current_user)) -> User:
    write_limiter.hit(str(user.id))
    return user


class Cache:
    def __init__(self, ttl: int = 300, max_items: int = 1000):
        self.ttl, self.max_items = ttl, max_items
        self.data, self.version = {}, 0
        self.lock = threading.Lock()

    def remember(self, key, load):
        with self.lock:
            item, version = self.data.get(key), self.version
        if item and item[1] > time.monotonic():
            return item[0]
        value = load()
        with self.lock:
            # jangan simpan data lama jika ada penulisan saat query berjalan
            if version == self.version:
                if len(self.data) >= self.max_items:
                    self.data.clear()
                self.data[key] = (value, time.monotonic() + self.ttl)
        return value

    def flush(self):
        with self.lock:
            self.data.clear()
            self.version += 1


cache = Cache()

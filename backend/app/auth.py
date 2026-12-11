"""Auth: salted PBKDF2 password hashing (stdlib) + JWT bearer tokens."""
import hashlib, hmac, os, secrets, datetime
import jwt
from fastapi import Depends, HTTPException, Header
from sqlalchemy.orm import Session
from .db import User

SECRET_FILE = os.path.join(os.path.dirname(__file__), "..", ".secret_key")

def _secret() -> bytes:
    configured = os.environ.get("FARRAZ_JWT_SECRET")
    if configured:
        return configured.encode()
    if os.environ.get("RENDER") == "true":
        raise RuntimeError("Set FARRAZ_JWT_SECRET on Render.")
    if os.path.exists(SECRET_FILE):
        return open(SECRET_FILE, "rb").read().strip()
    key = secrets.token_hex(32).encode()
    with open(SECRET_FILE, "wb") as f:
        f.write(key)
    return key

def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 120_000)
    return f"{salt}${dk.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        salt, _ = stored.split("$", 1)
    except ValueError:
        return False
    return hmac.compare_digest(hash_password(password, salt), stored)

def make_token(user_id: int, role: str) -> str:
    payload = {"sub": str(user_id), "role": role,
               "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=12)}
    return jwt.encode(payload, _secret(), algorithm="HS256")

def get_db():
    from .db import SessionLocal
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing bearer token")
    try:
        payload = jwt.decode(authorization[7:], _secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "User not found")
    return user

def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrator role required")
    return user

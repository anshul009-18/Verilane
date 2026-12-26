import hashlib, secrets
from datetime import timedelta
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .db import AuditLog, Organization, Token, User, now
from .deps import get_db

bearer = HTTPBearer(auto_error=False)
digest = lambda token: hashlib.sha256(token.encode()).hexdigest()

def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()}"

def verify(password, stored):
    return secrets.compare_digest(hash_password(password, bytes.fromhex(stored.split("$")[0])), stored)

def create_user(db, org_name, email, password, role):
    if len(password) < 12: raise ValueError("Password needs 12 or more characters")
    org = db.query(Organization).filter_by(name=org_name).first()
    if not org:
        org = Organization(name=org_name); db.add(org); db.flush()
    user = User(org_id=org.id, email=email.lower(), password_hash=hash_password(password), role=role)
    db.add(user)
    return user

def audit(db, user, action, target):
    db.add(AuditLog(org_id=user.org_id, actor=user.email, action=action, target=str(target)[:200]))

def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(get_db)):
    token = db.get(Token, digest(creds.credentials)) if creds else None
    if not token or token.expires_at < now(): raise HTTPException(401, "Sign in required")
    return db.get(User, token.user_id)

def admin_user(user=Depends(current_user)):
    if user.role != "admin": raise HTTPException(403, "Admin role required")
    return user

def open_session(db, user, remember=False):
    token = secrets.token_urlsafe(32)
    db.add(Token(digest=digest(token), user_id=user.id, expires_at=now() + timedelta(days=30) if remember else now() + timedelta(hours=12)))
    return token

from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from ..db import AuditLog, Organization, Token, User
from ..deps import get_db
from ..security import admin_user, audit, bearer, create_user, current_user, digest, hash_password, open_session, verify

router = APIRouter()
DUMMY = hash_password("unknown-user-timing")

class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)
    remember: bool = False

class NewUser(BaseModel):
    email: EmailStr = Field(max_length=200)
    password: str = Field(min_length=12, max_length=200)
    role: Literal["admin", "agent"] = "agent"

@router.post("/api/auth/login")
def login(body: Login, db=Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.lower()).first()
    if not verify(body.password, user.password_hash if user else DUMMY) or not user:
        raise HTTPException(401, "Wrong username or password")
    token = open_session(db, user, body.remember); audit(db, user, "signed in", user.id); db.commit()
    return {"token": token}

@router.get("/api/auth/me")
def me(user=Depends(current_user), db=Depends(get_db)):
    return {"id": user.id, "email": user.email, "role": user.role, "name": user.name,
            "organisation": db.get(Organization, user.org_id).name}

@router.post("/api/auth/logout", status_code=204)
def logout(creds=Depends(bearer), user=Depends(current_user), db=Depends(get_db)):
    db.delete(db.get(Token, digest(creds.credentials))); db.commit()

@router.get("/api/audit")
def audit_log(user=Depends(admin_user), db=Depends(get_db)):
    rows = db.query(AuditLog).filter_by(org_id=user.org_id).order_by(AuditLog.id.desc()).limit(200)
    return [{"at": r.created_at, "actor": r.actor, "action": r.action, "target": r.target} for r in rows]

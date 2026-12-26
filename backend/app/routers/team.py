import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from ..db import Organization, Ticket, Token, User
from ..deps import get_db
from ..security import admin_user, audit, create_user, current_user
from .account import deliver, link

router = APIRouter()
Role = Literal["admin", "agent"]

class NewUser(BaseModel):
    email: EmailStr = Field(max_length=200)
    name: str = Field("", max_length=100)
    password: str | None = Field(None, min_length=12, max_length=200)  # leave out to invite
    role: Role = "agent"

class NewRole(BaseModel): role: Role
class Rename(BaseModel): name: str = Field(min_length=2, max_length=100)

def member(db, user_id, admin):
    other = db.get(User, user_id)
    if not other or other.org_id != admin.org_id: raise HTTPException(404, "Member not found")
    if other.id == admin.id: raise HTTPException(409, "You cannot change or remove your own access")
    return other

@router.get("/api/users")
def users(user=Depends(current_user), db=Depends(get_db)):
    rows = db.query(User).filter_by(org_id=user.org_id).order_by(User.id)
    mine = db.query(Ticket).filter_by(org_id=user.org_id)
    return [{"id": u.id, "email": u.email, "name": u.name, "role": u.role,
             "assigned": mine.filter(Ticket.assignee_id == u.id, Ticket.status != "resolved").count(),
             "resolved": mine.filter(Ticket.assignee_id == u.id, Ticket.status == "resolved").count()} for u in rows]

@router.post("/api/users", status_code=201)
def add_user(body: NewUser, user=Depends(admin_user), db=Depends(get_db)):
    if db.query(User).filter_by(email=body.email.lower()).first(): raise HTTPException(409, "Email already in use")
    org = db.get(Organization, user.org_id)
    new = create_user(db, org.name, body.email, body.password or secrets.token_urlsafe(24), body.role)
    new.name = body.name.strip(); db.flush()
    invite = None if body.password else link(new, 3 * 86400)
    audit(db, user, "user added", body.email); db.commit()
    if invite: deliver(new.email, "INVITATION", invite)
    return {"id": new.id, "email": new.email, "role": new.role, "invite_link": invite}

@router.patch("/api/users/{user_id}")
def change_role(user_id: int, body: NewRole, user=Depends(admin_user), db=Depends(get_db)):
    other = member(db, user_id, user); other.role = body.role
    audit(db, user, "role changed", f"{other.email}: {body.role}"); db.commit()
    return {"id": other.id, "role": other.role}

@router.delete("/api/users/{user_id}", status_code=204)
def remove(user_id: int, user=Depends(admin_user), db=Depends(get_db)):
    other = member(db, user_id, user)
    db.query(Token).filter_by(user_id=other.id).delete()
    db.query(Ticket).filter_by(org_id=user.org_id, assignee_id=other.id).update({"assignee_id": None})
    audit(db, user, "user removed", other.email); db.delete(other); db.commit()

@router.put("/api/organisation")
def rename(body: Rename, user=Depends(admin_user), db=Depends(get_db)):
    name = body.name.strip()
    org = db.get(Organization, user.org_id)
    if name != org.name and db.query(Organization).filter_by(name=name).first():
        raise HTTPException(409, "That organisation name is taken")
    org.name = name; audit(db, user, "organisation renamed", name); db.commit()
    return {"name": name}

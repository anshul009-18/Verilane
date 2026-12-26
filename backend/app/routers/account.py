import hashlib, hmac, logging, os, secrets, smtplib, ssl, time
from email.message import EmailMessage
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from ..db import AuditLog, Organization, Token, User
from ..deps import get_db
from ..security import audit, create_user, current_user, hash_password, open_session, verify

router = APIRouter()
log = logging.getLogger("supportiq")
# Without SECRET_KEY, reset and invite links stop working when the server restarts
SECRET = os.getenv("SECRET_KEY", "").encode() or secrets.token_bytes(32)

Password = Field(min_length=12, max_length=200)
class Register(BaseModel):
    organisation: str = Field(min_length=2, max_length=100)
    email: EmailStr = Field(max_length=200)
    password: str = Password
    name: str = Field("", max_length=100)
class Profile(BaseModel): name: str = Field(min_length=1, max_length=100)
class Forgot(BaseModel): email: str = Field(max_length=200)
class Reset(BaseModel):
    token: str = Field(max_length=300)
    password: str = Password
class Change(BaseModel):
    current: str = Field(max_length=200)
    password: str = Password

def sign(user, expires):
    return hmac.new(SECRET, f"{user.id}.{expires}.{user.password_hash}".encode(), hashlib.sha256).hexdigest()

def link(user, seconds):
    expires = int(time.time()) + seconds
    return f"{os.getenv('APP_URL', 'http://localhost:3000')}/#reset={user.id}.{expires}.{sign(user, expires)}"

def deliver(email, subject, body):
    """Sends by SMTP when SMTP_HOST is set, otherwise prints to the server terminal."""
    host = os.getenv("SMTP_HOST")
    if not host:
        print(f"\n{subject} for {email}:\n{body}\n", flush=True); return
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = os.getenv("SMTP_FROM", os.getenv("SMTP_USER", "")), email, subject
    message.set_content(body)
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if os.getenv("SMTP_USER"): smtp.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD", ""))
            smtp.send_message(message)
    except OSError as e: log.error("email failed: %s", type(e).__name__)

def set_password(db, user, password):
    user.password_hash = hash_password(password)
    db.query(Token).filter_by(user_id=user.id).delete()  # sign out everywhere
    audit(db, user, "password changed", user.id)

@router.post("/api/auth/register", status_code=201)
def register(body: Register, db=Depends(get_db)):
    name, email = body.organisation.strip(), body.email.lower()
    # A new sign-up can never join an existing organisation
    if db.query(Organization).filter_by(name=name).first() or db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "That organisation or email is already registered")
    user = create_user(db, name, email, body.password, "admin"); user.name = body.name.strip(); db.flush()
    token = open_session(db, user); audit(db, user, "workspace created", name); db.commit()
    return {"token": token}

@router.post("/api/auth/forgot")
def forgot(body: Forgot, background: BackgroundTasks, db=Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.lower()).first()
    if user: background.add_task(deliver, user.email, "PASSWORD RESET", link(user, 900))
    return {"detail": "If that account exists, a reset link was created"}

@router.post("/api/auth/reset")
def reset(body: Reset, db=Depends(get_db)):
    try:
        uid, expires, signature = body.token.split(".")
        user = db.get(User, int(uid))
        ok = user and int(expires) > time.time() and hmac.compare_digest(sign(user, int(expires)), signature)
    except (ValueError, TypeError): ok = False
    if not ok: raise HTTPException(400, "This reset link is invalid or has expired")
    set_password(db, user, body.password); db.commit()
    return {"detail": "Password updated"}

@router.post("/api/auth/password")
def change(body: Change, db=Depends(get_db), user=Depends(current_user)):
    if not verify(body.current, user.password_hash): raise HTTPException(400, "Current password is wrong")
    set_password(db, user, body.password); db.commit()
    return {"detail": "Password updated"}

@router.put("/api/auth/profile")
def profile(body: Profile, db=Depends(get_db), user=Depends(current_user)):
    user.name = body.name.strip(); db.commit()
    return {"name": user.name}

@router.post("/api/auth/logout-all", status_code=204)
def logout_all(db=Depends(get_db), user=Depends(current_user)):
    db.query(Token).filter_by(user_id=user.id).delete()
    audit(db, user, "signed out everywhere", user.id); db.commit()

@router.get("/api/auth/activity")
def activity(db=Depends(get_db), user=Depends(current_user)):
    rows = db.query(AuditLog).filter(AuditLog.org_id == user.org_id, AuditLog.actor == user.email,
                                     AuditLog.action.in_(("workspace created", "signed in", "password changed", "signed out everywhere")))
    return [{"at": r.created_at, "action": r.action} for r in rows.order_by(AuditLog.id.desc()).limit(10)]

"""LOCAL DEMO ONLY: creates or resets a weak, publicly known admin login. Never use on a shared server."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "backend"))
from app.db import Organization, Session, User
from app.security import hash_password
with Session() as db:
    org = db.query(Organization).filter_by(name="Default").first()
    if not org:
        org = Organization(name="Default"); db.add(org); db.flush()
    user = db.query(User).filter_by(email="kisuke").first() or User(email="kisuke", org_id=org.id, role="admin")
    user.password_hash = hash_password("bankai")
    db.add(user); db.commit()
print("Demo login: kisuke / bankai")

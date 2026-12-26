"""Usage: python scripts/create_admin.py "Org name" email"""
import getpass, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "backend"))
from app.db import Session
from app.security import create_user
with Session() as db:
    create_user(db, sys.argv[1], sys.argv[2], getpass.getpass("Password (12+ characters): "), "admin")
    db.commit()
print("Admin created")

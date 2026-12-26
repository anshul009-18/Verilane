from datetime import timedelta
from fastapi import HTTPException
from .db import KnowledgeChunk, KnowledgeDocument, Session, Ticket, now

SLA_HOURS = {"critical": 4, "high": 8, "medium": 24, "low": 72}  # time allowed to resolve

def get_db():
    with Session() as s: yield s

def chunks(db, org_id):
    rows = db.query(KnowledgeChunk).join(KnowledgeDocument).filter(KnowledgeDocument.org_id == org_id)
    return [(c.document.name, c.text, c.id, c.embedding) for c in rows]

def find(db, ticket_id, org_id):
    t = db.get(Ticket, ticket_id)
    if not t or t.org_id != org_id: raise HTTPException(404, "Ticket not found")
    return t

def out(t, history=False):
    d = {c.name: getattr(t, c.name) for c in Ticket.__table__.columns}
    d |= {"customer_name": t.customer.name, "customer_email": t.customer.email}
    d["tags"] = t.tags or []
    d["due_at"] = t.created_at + timedelta(hours=SLA_HOURS[t.priority])
    d["overdue"] = (t.resolved_at or now()) > d["due_at"]
    if history: d["notes"] = [{"id": n.id, "author": n.author, "body": n.body, "at": n.created_at} for n in t.notes]
    if history: d["history"] = [{"action": e.action, "at": e.created_at} for e in t.events]
    return d

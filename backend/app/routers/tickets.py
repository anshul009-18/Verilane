import csv, io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query as Param, Response
from sqlalchemy import case, or_
from .. import services, trust
from ..db import Customer, Ticket, TicketEvent, TicketNote, User, now
from ..deps import chunks, find, get_db, out
from ..schemas import Bulk, NewTicket, Note, Priority, Status, Update
from ..security import admin_user, audit, current_user

router = APIRouter()

@router.post("/api/tickets", status_code=201)
def create(body: NewTicket, db=Depends(get_db), user=Depends(current_user)):
    email = body.customer_email.lower()
    customer = db.query(Customer).filter_by(org_id=user.org_id, email=email).first() or Customer(org_id=user.org_id, name=body.customer_name, email=email)
    a = services.analyze(body.subject, body.description, chunks(db, user.org_id))
    keys = ("category", "priority", "sentiment", "summary", "suggested_response", "sources", "escalation_reasons")
    t = Ticket(org_id=user.org_id, customer=customer, subject=body.subject, description=body.description,
               status="escalated" if a["escalation_reasons"] else "open", **{k: a[k] for k in keys})
    t.events.append(TicketEvent(action="created"))
    db.add(t); db.flush(); audit(db, user, "ticket created", t.id); db.commit()
    return out(t)

@router.get("/api/tickets")
def listing(status: Status | None = None, priority: Priority | None = None, category: str = "", q: str = "",
            assignee: int | None = None, customer: int | None = None, sort: Literal["newest", "oldest", "priority"] = "newest",
            limit: int = Param(100, ge=1, le=500), offset: int = Param(0, ge=0), db=Depends(get_db), user=Depends(current_user)):
    query = search(db, user.org_id, status, priority, category, q)
    if assignee is not None: query = query.filter(Ticket.assignee_id == (assignee or None))
    if customer: query = query.filter(Ticket.customer_id == customer)
    rank = case({"critical": 0, "high": 1, "medium": 2, "low": 3}, value=Ticket.priority)
    order = {"newest": [Ticket.id.desc()], "oldest": [Ticket.id], "priority": [rank, Ticket.id.desc()]}[sort]
    return [out(t) for t in query.order_by(*order).limit(limit).offset(offset)]

def search(db, org_id, status=None, priority=None, category="", q=""):
    query = db.query(Ticket).filter(Ticket.org_id == org_id)
    if status: query = query.filter_by(status=status)
    if priority: query = query.filter_by(priority=priority)
    if category: query = query.filter_by(category=category)
    if q: query = query.filter(or_(Ticket.subject.icontains(q, autoescape=True), Ticket.description.icontains(q, autoescape=True)))
    return query

def check_assignee(db, user_id, org_id):
    other = db.get(User, user_id) if user_id else None
    if user_id and (not other or other.org_id != org_id): raise HTTPException(422, "Unknown assignee")

def cell(value):  # stops spreadsheet apps running customer text as a formula
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text

@router.get("/api/tickets/export.csv")
def export(db=Depends(get_db), user=Depends(admin_user)):
    buffer = io.StringIO(); writer = csv.writer(buffer)
    columns = ("id", "subject", "customer_email", "category", "priority", "status", "created_at", "resolved_at")
    writer.writerow(columns)
    for t in search(db, user.org_id).order_by(Ticket.id):
        d = out(t); writer.writerow([cell(d[c]) if d[c] is not None else "" for c in columns])
    audit(db, user, "tickets exported", "csv"); db.commit()
    return Response(buffer.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=tickets.csv"})

@router.post("/api/tickets/bulk")
def bulk(body: Bulk, db=Depends(get_db), user=Depends(current_user)):
    found = [find(db, i, user.org_id) for i in set(body.ids)]
    check_assignee(db, body.assignee_id, user.org_id)
    for t in found:
        changed = []
        if body.priority: t.priority = body.priority; changed.append("priority")
        if body.assignee_id is not None: t.assignee_id = body.assignee_id or None; changed.append("assignee")
        if changed: t.events.append(TicketEvent(action=f"updated: {', '.join(changed)}")); audit(db, user, "ticket updated", t.id)
    db.commit()
    return {"updated": len(found)}

@router.post("/api/tickets/{ticket_id}/notes", status_code=201)
def add_note(ticket_id: int, body: Note, db=Depends(get_db), user=Depends(current_user)):
    t = find(db, ticket_id, user.org_id)
    t.notes.append(TicketNote(author=user.name or user.email, body=body.body)); db.commit()
    return out(t, True)

@router.get("/api/tickets/{ticket_id}")
def read(ticket_id: int, db=Depends(get_db), user=Depends(current_user)): return out(find(db, ticket_id, user.org_id), True)

def proof_of(db, t, org_id):
    return trust.assess(t.subject, t.description, t.category, t.priority, t.suggested_response, chunks(db, org_id))

@router.get("/api/tickets/{ticket_id}/proof")
def proof(ticket_id: int, db=Depends(get_db), user=Depends(current_user)):
    return proof_of(db, find(db, ticket_id, user.org_id), user.org_id)

@router.put("/api/tickets/{ticket_id}")
def update(ticket_id: int, body: Update, db=Depends(get_db), user=Depends(current_user)):
    t = find(db, ticket_id, user.org_id)
    sent = body.model_dump(exclude_none=True)
    if "assignee_id" in sent:
        check_assignee(db, sent["assignee_id"], user.org_id)
        sent["assignee_id"] = sent["assignee_id"] or None
    changes = {k: v for k, v in sent.items() if getattr(t, k) != v}
    if not changes: return out(t)
    for k, v in changes.items(): setattr(t, k, v)
    # An approval covers the question and the reply, so editing either one withdraws it
    if changes.keys() & {"suggested_response", "subject", "description"}: t.approved = False
    if t.status == "resolved" and not t.approved:
        raise HTTPException(409, "Approve the response before the ticket can be resolved")
    audit(db, user, "ticket updated", t.id)
    if "status" in changes: t.resolved_at = now() if t.status == "resolved" else None
    t.events.append(TicketEvent(action=f"updated: {', '.join(changes)}"))
    db.commit()
    return out(t)

@router.post("/api/tickets/{ticket_id}/approve")
def approve(ticket_id: int, db=Depends(get_db), user=Depends(current_user)):
    """Records human approval only. Nothing is ever sent."""
    t = find(db, ticket_id, user.org_id)
    blockers = proof_of(db, t, user.org_id)["blockers"]
    if blockers: raise HTTPException(409, "Critic blocked approval. " + "; ".join(blockers))
    t.approved = True
    t.events.append(TicketEvent(action=f"response approved by {user.email}"[:200]))
    audit(db, user, "response approved", t.id)
    db.commit()
    return out(t)

@router.delete("/api/tickets/{ticket_id}", status_code=204)
def delete(ticket_id: int, confirm: bool = False, db=Depends(get_db), user=Depends(admin_user)):
    t = find(db, ticket_id, user.org_id)
    if not confirm: raise HTTPException(400, "Pass confirm=true to delete")
    audit(db, user, "ticket deleted", t.id); db.delete(t); db.commit()

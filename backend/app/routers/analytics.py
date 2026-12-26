from collections import Counter
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy import func
from ..db import Customer, Ticket, TicketEvent, now
from ..deps import SLA_HOURS, get_db
from ..security import current_user

router = APIRouter()

@router.get("/api/analytics/overview")
def overview(db=Depends(get_db), user=Depends(current_user)):
    mine = Ticket.org_id == user.org_id
    def count(column): return dict(db.query(column, func.count()).filter(mine).group_by(column).all())
    status = count(Ticket.status)
    times = db.query(Ticket.created_at, Ticket.resolved_at).filter(mine, Ticket.resolved_at.is_not(None)).all()
    hours = [(end - start).total_seconds() / 3600 for start, end in times]
    today = now().date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    since = datetime.combine(days[0], datetime.min.time())
    def per_day(column):
        seen = Counter(v.date() for (v,) in db.query(column).filter(mine, column >= since))
        return [seen[d] for d in days]
    open_rows = db.query(Ticket.priority, Ticket.created_at).filter(mine, Ticket.status != "resolved")
    overdue = sum(now() > made + timedelta(hours=SLA_HOURS[p]) for p, made in open_rows)
    recent = db.query(TicketEvent, Ticket.subject).join(Ticket, Ticket.id == TicketEvent.ticket_id).filter(mine)
    activity = [{"ticket_id": e.ticket_id, "subject": subject, "action": e.action, "at": e.created_at}
                for e, subject in recent.order_by(TicketEvent.created_at.desc(), TicketEvent.id.desc()).limit(8)]
    return {"overdue": overdue, "activity": activity,
            "trend": {"days": days, "created": per_day(Ticket.created_at), "resolved": per_day(Ticket.resolved_at)},
            "total": sum(status.values()), **{s: status.get(s, 0) for s in ("open", "escalated", "resolved")},
            "by_category": count(Ticket.category), "by_urgency": count(Ticket.priority),
            "sentiment": count(Ticket.sentiment),
            "avg_resolution_hours": sum(hours) / len(hours) if hours else None}

@router.get("/api/customers")
def customers(q: str = "", db=Depends(get_db), user=Depends(current_user)):
    query = db.query(Customer, func.count(Ticket.id), func.max(Ticket.created_at)).outerjoin(Ticket, Ticket.customer_id == Customer.id)
    query = query.filter(Customer.org_id == user.org_id)
    if q: query = query.filter(Customer.name.icontains(q, autoescape=True) | Customer.email.icontains(q, autoescape=True))
    return [{"id": c.id, "name": c.name, "email": c.email, "tickets": n, "last_at": last}
            for c, n, last in query.group_by(Customer.id).order_by(func.count(Ticket.id).desc(), Customer.id).limit(200)]

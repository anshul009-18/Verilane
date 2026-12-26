"""Loads SYNTHETIC tickets and the sample policy into the Default organisation. Safe to re-run."""
import pathlib, random, sys
from datetime import timedelta
root = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(root / "backend"))
from app import services
from app.db import *
from app.deps import chunks

PROBLEMS = [("Payment failed at checkout", "My card payment failed twice and I am frustrated."),
    ("Charged twice for one order", "I was charged twice for the same order."),
    ("Package delivery delayed", "My package delivery is delayed by a week."),
    ("Courier never arrived", "The courier never arrived, please check the delivery urgently."),
    ("Account locked", "My account is locked and I cannot log in."),
    ("Password reset not working", "The password reset for my login failed."),
    ("Refund for damaged item", "I would like a refund for a damaged item."),
    ("App crashes on start", "The app shows an error and crashes. Terrible."),
    ("Opening hours", "Just wondering what your opening hours are."),
    ("Thanks and a question", "Thanks for the great service. Can I talk to a human about my delivery?")]
NAMES = [f"{a} {b}" for a, b in zip("Aarav Meera Kabir Zoya Rohan Nisha Dev Ananya Farhan Isha Vikram Sana Arjun Priya Neel Tara Joseph Kavya Imran Diya Harsh Leela Manav Ritu".split(),
    "Rao Iyer Shah Khan Das Pillai Menon Sen Ali Nair Singh Sheikh Reddy Bose Joshi Kapoor Mathew Gowda Qureshi Shetty Jain Varma Bhat Ghosh".split())]
DETAILS = ["", " Order placed last week.", " This is the second time I am writing.", " Please reply today.", " I am using the mobile app."]
TOTAL = 120
random.seed(7)
with Session() as db:
    org = db.query(Organization).filter_by(name="Default").one()
    mine = db.query(Customer).filter(Customer.org_id == org.id, Customer.email.like("%@synthetic.example"))
    have = db.query(Ticket).filter(Ticket.customer_id.in_([c.id for c in mine])).count()
    if have >= TOTAL:
        print("Synthetic data already present"); sys.exit()
    if not db.query(KnowledgeDocument).filter_by(org_id=org.id, name="sample_policy.txt").first():
        parts = [p.strip() for p in (root / "knowledge_base/sample_policy.txt").read_text().split("\n\n")[1:] if p.strip()]
        db.add(KnowledgeDocument(org_id=org.id, name="sample_policy.txt", chunks=[KnowledgeChunk(text=p) for p in parts])); db.flush()
    old = {c.email: c for c in mine}
    people = [old.get(e) or Customer(org_id=org.id, name=n, email=e) for n in NAMES for e in [f"{n.split()[0].lower()}@synthetic.example"]]
    docs = chunks(db, org.id)
    for i in range(have, TOTAL):
        subject, text = PROBLEMS[i % len(PROBLEMS)]
        text += random.choice(DETAILS)
        a = services.analyze(subject, text, docs)
        created = now() - timedelta(hours=random.randint(2, 330))
        done = i % 3 == 0
        t = Ticket(org_id=org.id, customer=random.choice(people), subject=subject, description=text,
                   status="resolved" if done else "escalated" if a["escalation_reasons"] else "open",
                   approved=done, created_at=created,
                   resolved_at=min(now(), created + timedelta(hours=random.randint(1, 30))) if done else None,
                   **{k: a[k] for k in ("category", "priority", "sentiment", "summary", "suggested_response", "sources", "escalation_reasons")})
        t.events.append(TicketEvent(action="created (synthetic)", created_at=created))
        if done: t.events.append(TicketEvent(action="approved and resolved (synthetic)", created_at=t.resolved_at))
        db.add(t)
    db.commit()
print(f"Added {TOTAL - have} synthetic tickets")

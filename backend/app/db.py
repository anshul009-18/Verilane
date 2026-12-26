import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, ForeignKey, UniqueConstraint, String, Text, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column as col, relationship, sessionmaker

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)

url = os.getenv("DATABASE_URL", "sqlite:///supportiq.db").replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(url, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
Session = sessionmaker(engine)

class Base(DeclarativeBase): pass

class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = col(primary_key=True)
    name: Mapped[str] = col(String(100), unique=True)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = col(primary_key=True)
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    email: Mapped[str] = col(String(200), unique=True)
    password_hash: Mapped[str] = col(String(200))
    role: Mapped[str] = col(String(10))
    name: Mapped[str] = col(String(100), default="")

class Token(Base):
    __tablename__ = "tokens"
    digest: Mapped[str] = col(String(64), primary_key=True)
    user_id: Mapped[int] = col(ForeignKey("users.id"))
    expires_at: Mapped[datetime]

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = col(primary_key=True)
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    actor: Mapped[str] = col(String(200))
    action: Mapped[str] = col(String(50))
    target: Mapped[str] = col(String(200))
    created_at: Mapped[datetime] = col(default=now)

class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("org_id", "email", name="uq_customer_org_email"),)
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    id: Mapped[int] = col(primary_key=True)
    name: Mapped[str] = col(String(100))
    email: Mapped[str] = col(String(200), index=True)

class Ticket(Base):
    __tablename__ = "tickets"
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    id: Mapped[int] = col(primary_key=True)
    customer_id: Mapped[int] = col(ForeignKey("customers.id"), index=True)
    subject: Mapped[str] = col(String(200))
    description: Mapped[str] = col(Text)
    category: Mapped[str] = col(String(30), index=True)
    priority: Mapped[str] = col(String(10), index=True)
    sentiment: Mapped[str] = col(String(10))
    status: Mapped[str] = col(String(12), index=True)
    summary: Mapped[str] = col(Text)
    suggested_response: Mapped[str] = col(Text)
    sources: Mapped[list] = col(JSON)
    escalation_reasons: Mapped[list] = col(JSON)
    approved: Mapped[bool] = col(default=False)
    created_at: Mapped[datetime] = col(default=now)
    resolved_at: Mapped[datetime | None]
    assignee_id: Mapped[int | None] = col(index=True)
    tags: Mapped[list] = col(JSON, default=list)
    notes: Mapped[list["TicketNote"]] = relationship(cascade="all, delete-orphan", order_by="TicketNote.id")
    customer: Mapped[Customer] = relationship()
    events: Mapped[list["TicketEvent"]] = relationship(cascade="all, delete-orphan")

class TicketEvent(Base):
    __tablename__ = "ticket_events"
    id: Mapped[int] = col(primary_key=True)
    ticket_id: Mapped[int] = col(ForeignKey("tickets.id"), index=True)
    action: Mapped[str] = col(String(200))
    created_at: Mapped[datetime] = col(default=now)

class TicketNote(Base):
    """Internal notes: never part of a customer reply."""
    __tablename__ = "ticket_notes"
    id: Mapped[int] = col(primary_key=True)
    ticket_id: Mapped[int] = col(ForeignKey("tickets.id"), index=True)
    author: Mapped[str] = col(String(200))
    body: Mapped[str] = col(Text)
    created_at: Mapped[datetime] = col(default=now)

class KnowledgeDocument(Base):
    __tablename__ = "documents"
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    id: Mapped[int] = col(primary_key=True)
    name: Mapped[str] = col(String(200))
    created_at: Mapped[datetime | None] = col(default=now)
    chunks: Mapped[list["KnowledgeChunk"]] = relationship(back_populates="document")

class KnowledgeChunk(Base):
    __tablename__ = "chunks"
    id: Mapped[int] = col(primary_key=True)
    document_id: Mapped[int] = col(ForeignKey("documents.id"), index=True)
    text: Mapped[str] = col(Text)
    embedding: Mapped[list | None] = col(JSON)
    document: Mapped[KnowledgeDocument] = relationship(back_populates="chunks")

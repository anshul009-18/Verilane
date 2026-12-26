# Verilane architecture

Next.js and Streamlit call a FastAPI backend, which uses SQLite or PostgreSQL through SQLAlchemy, with Alembic migrations.

## Decision flow
1. Rules (or an optional LLM) classify the ticket.
2. Keyword retrieval, optionally merged with FAISS, finds policy passages.
3. A reply is drafted; LLM drafts must pass a word-overlap check.
4. `trust.py` maps each claim to a passage, looks for conflicting sentences and missing details, and recommends an action.
5. A person approves. Policy conflicts and unsupported promises block approval.

Proof is computed when requested, so it always reflects the current draft and documents.

## Controls
Users and roles, organisation isolation, hashed passwords (scrypt), expiring tokens, audit log, approval before resolution.

## Limitations
- The critic is rule-based. It is not a second model and can miss changes of meaning.
- Conflict detection only finds similarly worded sentences with different numbers or negation. Documents have no versioning.
- Rate limiting is in memory, per process. The web session token is in sessionStorage.
- Real LLM, semantic search and Docker are untested.

"""Embeds chunks uploaded while EMBEDDINGS was off."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "backend"))
from app import providers
from app.db import KnowledgeChunk, Session
with Session() as db:
    rows = [c for c in db.query(KnowledgeChunk) if not c.embedding]
    for row, vector in zip(rows, providers.embed([c.text for c in rows]) if rows else []): row.embedding = vector
    db.commit()
    print(f"{sum(bool(r.embedding) for r in rows)} of {len(rows)} chunks embedded")

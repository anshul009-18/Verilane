import os
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from .middleware import guard
from .routers import ai, analytics, auth, knowledge, team, tickets

app = FastAPI(title="Verilane")
app.middleware("http")(guard)
from .routers import account
for module in (account, auth, team, tickets, ai, knowledge, analytics):
    app.include_router(module.router)

@app.get("/", include_in_schema=False)
def root(): return RedirectResponse("/docs")

@app.get("/api/health")
def health(): return {"status": "ok", "ai_mode": "llm" if os.getenv("LLM_API_KEY") else "mock"}

from sqlalchemy import event
from .db import engine

if engine.dialect.name == "sqlite":  # app connections only, so migrations are unaffected
    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

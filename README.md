<p align="center"><img src="web/public/logo.png" alt="Verilane logo" width="180"></p>

# Verilane

## Project overview
Verilane classifies support tickets, drafts replies from your policy documents and sends risky cases to a person. It helps agents answer consistently and see why each draft can or cannot be trusted. Nothing is sent to customers.

## Problem statement
Support teams handle repetitive tickets under time pressure. AI drafts can save time, but an unsupported or wrong reply on a payment or account issue is costly. Agents need to see the evidence and keep the final decision.

## Key features
- **Trust Trail:** Triage → Evidence → Risk check → Human approval → Resolution, on every ticket and inbox row.
- A ticket cannot be resolved until its reply is approved. Editing the question or the reply withdraws approval.
- **Claim-level proof:** each reply claim is linked to a policy passage or marked unsupported.
- **Rule-based critic:** flags missing details and policy conflicts, and blocks approval on conflicts or unsupported promises.
- Category, priority, sentiment and escalation rules.
- **Tickets:** assignment, tags, internal notes, due times, filters, sorting, bulk updates and CSV export.
- **Accounts:** sign-up, password reset and change, "remember me", sign out everywhere and sign-in history.
- **Team:** invite links, admin and agent roles, organisation isolation and an audit log.
- TXT, PDF and DOCX knowledge upload with preview, source-cited drafts and a word-overlap support check.
- Overview with a 14-day trend, customers page, light and dark mode and a phone layout.
- Optional LLM and semantic search.

## Screenshots
Synthetic data, mock AI mode.

![Overview](docs/screenshots/overview.png)
![Ticket workspace](docs/screenshots/workspace.png)
![Sign in](docs/screenshots/login.png)

## Technology stack
| Layer | Tools |
|---|---|
| API | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Web | Next.js 16, React 19, TypeScript, CSS |
| Admin UI | Streamlit, pandas |
| Data | SQLite (default), PostgreSQL |
| AI | Rule-based mock; optional OpenAI-compatible LLM, Sentence Transformers, FAISS |
| Quality and deployment | Pytest, Docker Compose |

## Architecture and system design
```mermaid
graph LR
  Web[Next.js] --> API[FastAPI]
  Admin[Streamlit] --> API
  API --> DB[(SQLite / PostgreSQL)]
  API --> Triage[Classify and escalate]
  Triage --> Retrieve[Keyword + optional FAISS]
  Retrieve --> Draft[Draft reply]
  Draft --> Check[Support check]
  Check --> Human[Human approval]
```
If a draft fails the check, a fallback reply is used and the ticket is escalated. More detail: [docs/architecture.md](docs/architecture.md).

## Project structure
```
backend/app/     API, routers, services, security
frontend/        Streamlit app
web/             Next.js agent desk
migrations/      Alembic migrations
scripts/         seeding, users, reindexing
knowledge_base/  sample policy
evaluations/     labelled cases and report
tests/           Pytest tests
docs/            architecture and screenshots
```

## Prerequisites
- Python 3.11
- Node.js 20.9 or later, with npm
- macOS or Linux shell (`run.sh` uses `lsof`)
- Docker (optional, not yet tested)

## Installation and setup
```bash
git clone https://github.com/anshul009-18/Verilane.git verilane
cd verilane
python3.11 -m venv .venv
source .venv/bin/activate
bash run.sh
```
`run.sh` installs dependencies, backs up an existing SQLite database, migrates it, creates the demo login, seeds synthetic tickets and starts all three servers.

### Local login
| Username | Password |
|---|---|
| `kisuke` | `bankai` |

> **Local demo only.** This weak password is public and is reset on every `run.sh` start. Before sharing or deploying, remove `scripts/demo_user.py` from `run.sh`, delete or change that account, and create your own with `python scripts/create_admin.py Default you@example.com`.

## Environment configuration
See `.env.example`. The app does not load `.env` by itself, so export the values first:

```bash
set -a; source .env; set +a
bash run.sh
```

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Database connection | `sqlite:///supportiq.db` |
| `LLM_API_KEY` | Enables the real LLM | unset (mock mode) |
| `LLM_MODEL` | Model name | set with your key |
| `LLM_BASE_URL` | OpenAI-compatible endpoint | `https://api.openai.com/v1` |
| `EMBEDDINGS` | `1` enables semantic search | unset |
| `RATE_LIMIT` | API request limit | `300` |
| `API_URL` | API address used by the UIs | `http://127.0.0.1:8000` |
| `APP_URL` | Web address used in reset and invite links | `http://localhost:3000` |
| `SECRET_KEY` | Keeps those links valid after a restart | random on each start |
| `SMTP_HOST` | Mail server for those links | unset (printed in terminal) |
| `SMTP_PORT` | Mail server port (STARTTLS) | `587` |
| `SMTP_USER`, `SMTP_PASSWORD` | Mail server login | unset |
| `SMTP_FROM` | Sender address | `SMTP_USER` |

For semantic search, first run `pip install -r requirements-semantic.txt`. The database keeps its earlier name, `supportiq.db`, so existing data is preserved.

## Usage guide
| App | Address |
|---|---|
| Web app | http://localhost:3000 |
| Streamlit admin | http://localhost:8501 |
| API docs | http://127.0.0.1:8000/docs |

1. Sign in and create a ticket, or open a seeded one.
2. Read the Trust Trail and the cited source.
3. Edit the draft, save it, approve it, then resolve the ticket.
4. Upload policies under **Knowledge base**, and assign tickets or add notes from the inbox.
5. To see conflict blocking, upload `knowledge_base/conflicting_policy.txt` there, then reopen a refund or payment ticket. Delete that document afterwards, or approvals on related tickets stay blocked.
6. Admins can read the audit log under **Team**. Streamlit offers a separate admin view.

Run tests with `bash test.sh`. Stop the servers with Ctrl+C.

### Accounts
Use **Create account** for a new, empty workspace. Admins add people under **Team**, and each invite link works once and expires in 3 days. **Forgot password** creates a 15-minute, single-use link. Without `SMTP_HOST`, both kinds of link print in the server terminal. Email addresses are not verified.

## Performance and scalability
Measured on 22 self-written synthetic cases in mock mode, so not an independent benchmark:

| Metric | Result |
|---|---|
| Category accuracy | 16/22 |
| Priority accuracy | 21/22 |
| Correct policy section in top 3 | 13/14 on tuned cases (6/14 before) |
| Extra queries: hit in top 3 | 5/8 (0/8 without synonyms) |
| Extra queries: correct abstention | 3/4 |
| Correct abstention | 8/8 |
| Citation check | 6/7 |

Stemming and synonym groups were added after seeing the 22 cases, so 13/14 is not a held-out result. The extra queries (`python evaluations/unseen.py`) are a better guide, though the same author wrote them. Set `EMBEDDINGS=1` to measure hybrid retrieval.

`python evaluations/reliability.py` runs 7 critic cases: 6 pass. The failure is a reworded change of meaning that word matching cannot catch.

Limits: keyword retrieval misses paraphrases; vectors are searched without a persisted index; no load testing; real LLM and semantic search are untested; no TLS; email sending is untested; no email verification, notifications, attachments or customer portal.

## License
No licence has been chosen, so all rights are reserved by the author. Add a `LICENSE` file before inviting reuse.

## Acknowledgements and credits
- FastAPI, SQLAlchemy, Alembic, Streamlit, Next.js, React, Sentence Transformers and FAISS.
- Bricolage Grotesque, via Google Fonts.
- Logo mark: cropped from a supplied "Ticket Funk" logo image. Rights belong to its owner; confirm permission before public use.

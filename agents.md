# agents.md: how humans and coding agents work in this repo

> **Every coding agent must read this file in full before touching code**, then read the files in "Read order". Humans: paste this instruction into your agent at the start of every session:
> *"Read agents.md and follow it exactly. Your task is <TASK-ID> from tasks.md."*

Team: **Adeel**, **Ubaid**, **Ismail**. Each person drives their own coding agent(s). Everyone works on **`main` only**.

---

## 1. Read order (before the first task of a session)
1. `agents.md` (this file): rules, ownership, contracts, git workflow.
2. `tasks.md`: find your task ID, its files, dependencies and acceptance checks.
3. `requirements.md`: the requirement IDs your task cites.
4. `architecture.md`: the sections your task cites (don't read all 1,000 lines unless needed).
5. `decision.md`: accepted decisions you must not change.
6. `design.md`: **only if your task touches the frontend**.
7. `plan.md`: timeline and milestones (for context).

If something in these files contradicts the brief PDF, the brief wins. Stop and tell your human; don't guess.

---

## 2. Git workflow: pull and push after every task (mandatory)

We only use `main`. No feature branches, no PRs, no force pushes.

**Before starting a task:**
```bash
git checkout main
git pull --rebase origin main
```

**While working:** commit small and often (every 15–30 min of work is fine), but push only when the code runs and tests pass.

**When the task is done (every single task):**
```bash
# 1. run checks (section 7)
pytest -q                                  # if backend touched
cd frontend && npm run build && cd ..      # if frontend touched
# 2. make sure nothing runtime-generated is staged
git status --porcelain                     # must list only your intended files
# 3. update tasks.md: tick your task, add the short commit hash later if you like
git add <your files> tasks.md
git commit -m "[U3] pricing engine: bulk tiers, piece pricing, rounding"
# 4. pull again (others pushed meanwhile), then push
git pull --rebase origin main
pytest -q                                  # re-run if the pull brought changes
git push origin main
```

**Rules:**
- Commit message format: `[TASK-ID] short summary` (e.g. `[A2]`, `[I5]`, `[U7]`). Use `[decision]`, `[docs]` or `[fix]` for non-task commits.
- **Never** `git push --force`, `git reset --hard origin/...` on shared work, `git rebase -i`, or create branches.
- **Never** commit: `.env`, `data/`, `outputs/`, `logs/`, `*.db*`, `node_modules/`, `frontend/dist/`, `__pycache__/`, media files, API keys. Check `git status` before every commit. Use `git add <paths>`, never `git add -A` blindly.
- **Rebase conflicts:** keep the other person's changes plus yours. If the conflict is in a file you don't own, take *theirs* and re-apply your one-line change (shared files are append-only). Then run tests and `git rebase --continue`. If unsure, stop and ask your human. Never delete someone else's code to make a conflict go away.
- If `git push` is rejected, `git pull --rebase origin main` and try again. Never force.
- Push at least once per finished task. **Don't sit on unpushed work for more than ~40 minutes**; others depend on it.
- Pull before reading another person's module to integrate with it.

---

## 3. Ownership: who may edit what

Agents edit **only files owned by their human**, plus the shared files listed below under their rules. Need a change in someone else's file? Ask that person (or write a short note in `tasks.md` under "Requests"). Don't edit it yourself.

| Path | Owner | Notes |
|---|---|---|
| `backend/app/main.py`, `config.py`, `db.py` | **Ubaid** | Others may add **one line** to register their router (append-only) |
| `backend/app/models/` | **Ubaid** | Full schema from arch §3 created in U1; others request new columns |
| `backend/app/importer/`, `backend/app/cli.py`, `seed/`, `config/thresholds.yaml`, `config/units.yaml`, `config/category_aliases.csv` | **Ubaid** | |
| `backend/app/domain/` (units, normalizer, matching, memory, pricing, stock, credit, ledger, risk, questions, confirm, fsm, versions, engine) | **Ubaid** | Pure Python, no LLM imports |
| `backend/app/llm/`, `backend/app/pipeline/` (orchestrator, ingest, media processing, stt, ocr, langdetect, extract, schemas, prompts) | **Adeel** | Only package that calls LLMs |
| `backend/app/safety/` (redact, injection, ratelimit, audit) | **Adeel** | |
| `backend/app/trace/`, `backend/app/replies/` (templates, render, validator, phrasing), `backend/app/outputs/` (invoice, exports, invoice template), `config/few_shots.yaml`, `static/fonts/` | **Adeel** | |
| `backend/app/channels/` (base, meta, twilio, sim, outbound, media download) | **Ismail** | |
| `backend/app/owner/` (auth, api), `backend/app/events/` (sse) | **Ismail** | Calls `domain/engine.py` for any state change |
| `frontend/` (everything) | **Ismail** | Follow `design.md` |
| `tests/test_<area>_*.py` | owner of that area | Name tests by area: `test_domain_*`, `test_pipeline_*`, `test_channels_*` |
| `requirements.txt` | Ubaid creates (U1) | **Shared, append-only:** add lines at the bottom; never reorder or remove others' lines |
| `.env.example` | Ubaid creates (U1) | **Shared, append-only** |
| `.gitignore` | Ubaid creates (U1) | **Shared, append-only** |
| `tasks.md` | everyone | Only tick/edit **your own** section; add requests at the bottom |
| `decision.md` | everyone | Append-only, see its "How to add a decision" |
| `README.md`, `architecture.md`, `requirements.md`, `plan.md`, `agents.md` | team | Edit only when your human asks; commit as `[docs]` |
| `design.md` | **Ismail** | Others read only |

---

## 4. Interface contracts (write these first; everyone codes against them)

These are the seams that let the three of us work in parallel. Each owner creates their contract file in their **first task** (by **10:20**, milestone M0) with exactly these names. Use stubs/fakes until the real implementation lands. **Changing a contract needs a `decision.md` entry and a message to the team.**

### 4.1 Channels (Ismail): `backend/app/channels/base.py`
```python
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

Channel = Literal["meta", "twilio", "sim"]

@dataclass
class IncomingMessage:
    channel: Channel
    provider_msg_id: str              # wamid / MessageSid / uuid
    sender_e164: str                  # normalized "+923005550192"
    ts: datetime                      # provider timestamp (UTC)
    type: Literal["text", "audio", "image", "interactive", "unsupported"]
    text: str | None = None
    media_bytes: bytes | None = None  # already downloaded by the adapter
    media_mime: str | None = None     # "audio/ogg", "image/jpeg"
    interactive_id: str | None = None # "q{pending_question_id}:{option_key}"
    interactive_title: str | None = None

@dataclass
class Button:
    id: str
    title: str                        # <= 20 chars

@dataclass
class ListRow:
    id: str
    title: str                        # <= 24 chars
    description: str | None = None    # <= 72 chars

@dataclass
class OutgoingMessage:
    to_e164: str
    text: str                         # <= 4096 chars
    header: str | None = None         # <= 60 chars
    footer: str | None = None         # <= 60 chars
    buttons: list[Button] = field(default_factory=list)    # <= 3
    list_rows: list[ListRow] = field(default_factory=list) # <= 10
    list_button: str | None = None    # <= 20 chars
    document: bytes | None = None
    filename: str | None = None
    caption: str | None = None        # <= 1024 chars
    reply_for_msg_id: str | None = None

@dataclass
class SendResult:
    ok: bool
    provider_msg_id: str | None
    error_code: str | None = None
    error: str | None = None
```
`backend/app/channels/outbound.py`: `async def send(msg: OutgoingMessage) -> SendResult` (picks the adapter from `CHANNELS` + customer's channel, paces per recipient, renders buttons as numbered text on channels without interactive support).

### 4.2 Extraction (Adeel): `backend/app/pipeline/schemas.py`
Exactly the Pydantic models in **architecture §4** (`Line`, `Edit`, `Answer`, `Extraction`, `Intent`, `Unit`), field order included (`transcript` first, `raw_span` first in `Line`).

`backend/app/pipeline/orchestrator.py`: `async def process_message(msg: IncomingMessage) -> None` (the only entry point channels call, from a background task).

### 4.3 Domain engine (Ubaid): `backend/app/domain/engine.py`
```python
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

@dataclass
class TurnContext:
    customer_id: str          # pseudonymous "C-xxxx"
    channel: str
    trace_id: str
    language: str             # "roman_urdu" | "urdu" | "english" | "mixed"
    now: datetime
    input_type: str           # "text" | "audio" | "image" | "interactive"
    raw_text_hash: str | None = None
    media_sha256: str | None = None
    stt_confidence: float | None = None

@dataclass
class Option:
    id: str                   # "q{pending_question_id}:{option_key}"
    label: str                # button title / list row title
    description: str | None = None

@dataclass
class ReplyPlan:
    template_key: str         # e.g. "ask_substitute", "confirm_summary", "v2_diff", "holding_owner"
    facts: dict[str, Any]     # every number/name the template may print, computed by code
    options: list[Option] = field(default_factory=list)
    attach_invoice: tuple[str, int] | None = None   # (order_id, version)

@dataclass
class DomainEvent:
    type: str                 # "order_updated", "decision_created", "stock_changed", "low_stock", ...
    payload: dict[str, Any]

@dataclass
class DomainResult:
    replies: list[ReplyPlan]
    events: list[DomainEvent]
    flags: list[str]          # risk flag names for the trace

def resolve_customer(sender_e164: str, channel: str) -> tuple[str, bool]: ...   # (customer_id, is_new)
def handle_extraction(ctx: TurnContext, ex: "Extraction") -> DomainResult: ...
def handle_interactive(ctx: TurnContext, interactive_id: str) -> DomainResult: ...
# owner actions (called by owner/api.py)
def owner_approve(decision_id: int, actor: str) -> DomainResult: ...
def owner_correct(decision_id: int, correction: dict, actor: str) -> DomainResult: ...
def owner_reject(decision_id: int, actor: str, reason: str | None) -> DomainResult: ...
def set_order_status(order_id: str, status: str, actor: str) -> DomainResult: ...
def candidate_names(text: str, customer_id: str, k: int = 10) -> list[str]: ...  # for the LLM prompt (names only, no prices)
def vocabulary_terms() -> list[str]: ...  # catalog aliases + brand names + unit words, for the Whisper prompt
```

Read models for the dashboard (Ubaid), `backend/app/domain/queries.py`. Each returns plain dicts or Pydantic models ready for JSON; money is still paisa and the UI formats it:
```python
def get_board() -> dict            # {"new": [...], "needs_clarification": [...], "packed": [...], "delivered": [...]} per D-015
def get_order_detail(order_id: str) -> dict   # versions, lines, diff_json, pdf paths, messages, stock moves, ledger rows
def list_decisions(status: str = "open") -> list[dict]   # with redacted transcript + draft
def get_stock() -> list[dict]      # sku, names, available, reorder_level, status OK/LOW/OUT, price
def get_daily_summary(day: date) -> dict      # sales, credit, cash, by-status, top items, tokens by provider
```
Ubaid ships a **stub** in U1 that returns a fixed `ReplyPlan("echo", {"text": ...})`. That lets Adeel and Ismail build end-to-end before the real engine lands.

### 4.4 Replies (Adeel): `backend/app/replies/render.py`
`def render(plan: ReplyPlan, to_e164: str, language: str) -> OutgoingMessage` fills templates, enforces Meta length limits, and runs the validator (arch §6).

### 4.5 Trace (Adeel): `backend/app/trace/tracer.py`
```python
def new_trace(provider_msg_id: str | None, customer_pid: str | None, channel: str) -> str
@asynccontextmanager
async def span(trace_id: str, step: str, provider: str = "code", model: str | None = None): ...
    # yields an object with .set_input(redacted), .set_output(obj), .set_usage(raw_usage, input_tokens, output_tokens, thinking_tokens, cached_tokens), .add_flags(list), .set_error(str)
def code_span(trace_id: str, step: str, input: Any, output: Any, flags: list[str] | None = None, latency_ms: int = 0) -> None
```
Ubaid's domain calls `code_span` for each deterministic step. A no-op stub ships in A1.

### 4.6 Events (Ismail): `backend/app/events/sse.py`
`def publish(event: DomainEvent) -> None` (non-blocking, in-process broadcaster). No-op stub in I1.

### 4.7 Outputs (Adeel): `backend/app/outputs/`
`async def render_invoice(order_id: str, version: int, lang: str) -> Path` · `def export_stock() -> Path` · `def export_ledger(day: date) -> Path`.

### 4.8 Importer (Ubaid): `backend/app/importer/loader.py`
`def import_dir(path: Path) -> ImportReport` · `def import_file(kind: str, path: Path) -> ImportReport` · `def reset_demo() -> None`.

---

## 5. Non-negotiable rules for agents (breaking these can disqualify us)

1. **No hardcoded test data.** Never put SKUs, prices, customer names/phones, or any sentence from the brief (e.g. the sample voice note, "500 kg cheeni", "Kal wale anday…") in app code, prompts, few-shots, or the Whisper vocabulary prompt. App code reads data from `seed/`/`inputs/` files and the DB. Tests may load `seed/practice/*.jsonl`, never inline brief sentences in `backend/app/`.
2. **Code for math, models for language.** No LLM computes prices, totals, stock, credit or units. The extraction schema has no money fields (D-004). Money is integer paisa (D-003).
3. **Real token logs only.** Token counts come from provider usage fields; store raw usage JSON. Never estimate or invent token numbers. If the provider doesn't report them, write NULL + "not reported".
4. **One question at a time; never guess money.** Don't add code paths that send two questions or auto-pick a price-differing item.
5. **Owner actions only in the dashboard** behind JWT (D-023). Nothing a customer sends can approve, discount, change a balance or mark an order.
6. **Secrets:** read keys from `.env` via `config.py`. Never print keys, never commit `.env`, never paste keys into code or tests.
7. **Privacy:** never send phone numbers, names, balances or history to an LLM. Use `safety/redact.py`. Mask phones in logs/UI (`+92-300-***-0192`).
8. **Runtime files go to ignored folders** (`data/`, `outputs/`, `logs/`). Create folders at startup with `mkdir(parents=True, exist_ok=True)`. Running the app must never change a tracked file (`git status` must stay clean).
9. **Follow accepted decisions** in `decision.md`. Don't swap libraries, models or patterns on your own.
10. **Stay in your lane:** only edit files your human owns (section 3).
11. **No new heavy dependencies** (PyTorch, LangChain, etc.) without a `decision.md` entry. Pin versions in `requirements.txt`.
12. **Don't break `main`.** If your push breaks someone else's tests, fix it or revert your commit immediately.

---

## 6. Coding conventions

- Python 3.12, FastAPI, Pydantic v2, SQLModel. Type hints everywhere. `async` for I/O (LLM, HTTP, channels); domain functions are sync and pure where possible.
- Package root: `backend/app/`. Run from repo root: `uvicorn backend.app.main:app` (or `python -m backend.app.cli ...`). Keep imports absolute: `from backend.app.domain.pricing import ...`.
- Config only via `backend/app/config.py` (pydantic-settings reading `.env` + `config/*.yaml`). No `os.getenv` scattered in modules.
- Logging: `logging.getLogger(__name__)`; never log raw phones, keys or full message text (use redacted forms).
- Errors: never crash the webhook. Catch, write a span with the error, degrade per arch §16.
- UTF-8 everywhere (`PYTHONUTF8=1` on Windows). Read CSVs with `encoding="utf-8-sig"`.
- Frontend: Vite + React + TypeScript, Tailwind, shadcn/ui, TanStack Query; follow `design.md`.
- Keep functions small and named after the domain ("price_line", "apply_edit"). The drawn team member has to explain them.
- Comments: explain *why* (rule, requirement ID), not *what*. Reference requirement IDs, e.g. `# FR-5.4: block edits after packed`.

---

## 7. Definition of done (every task)

A task is done only when **all** of these hold:
1. The task's **acceptance checks** in `tasks.md` pass (run them; paste the command output summary in your commit body if short).
2. `pytest -q` passes (backend), or `npm run build` passes (frontend).
3. The app still starts: `uvicorn backend.app.main:app --port 8000` boots without errors, and `/health` returns 200 (once it exists).
4. `git status --porcelain` shows no runtime files.
5. No rule in section 5 is broken (quick self-review: grep your diff for brief sentences, keys, `float` money, LLM calls in `domain/`).
6. `tasks.md` updated (your checkbox ticked), committed with `[TASK-ID]`, **pulled and pushed to `main`**.

---

## 8. Working in parallel without blocking

- **Contracts first** (section 4, milestone M0). After M0, nobody waits on anybody: code against the contract and use the stubs.
- If you need something that isn't built yet, write a **local fake** in your own test file (e.g. a fake `send()` in `tests/test_pipeline_*.py`). Don't edit the other person's module.
- Integration happens at milestones M1–M3 (see `plan.md`). At each milestone, all three pull, run the milestone check together, and fix only their own parts.
- Found a bug in someone else's code? Tell them, or add it to "Requests" at the bottom of `tasks.md`. Fix it yourself only if they agree and it's tiny; commit it as `[fix] ... (for <name>)`.
- Shared append-only files (`requirements.txt`, `.env.example`, `.gitignore`, router lines in `main.py`): add your lines at the end and push quickly so conflicts stay tiny.

---

## 9. Environment and commands (Windows laptop)

```powershell
py -3.12 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
copy .env.example .env        # fill keys locally; never commit
python -m backend.app.cli seed
uvicorn backend.app.main:app --port 8000          # dev: add --reload (not with Playwright running)
cd frontend; npm ci; npm run dev                  # dev server; demo uses npm run build + FastAPI static
pytest -q
```
Use `npm ci`, not `npm install`, after the lockfile exists, so `package-lock.json` doesn't change.

---

## 10. Freeze and judging rules

- **12:35 PM**: bug fixes only, no new features.
- **12:50 PM**: final commit. Everyone pulls, runs the full rehearsal, `git status --porcelain` empty.
- **1:00 PM**: submit repo link + `git log -1 --format=%H`. Default hard freeze is 1:15 PM (D-025). **After submission: no commits at all, no pushes, no file edits in the repo folder.** Not even docs.
- During judging, nobody runs formatters, `npm install`, or anything that writes tracked files.

---

## 11. When an agent is unsure

Stop and ask your human. This applies when the task is ambiguous, a contract seems wrong, a decision seems to conflict with the brief, a dependency isn't pushed yet, or a fix needs someone else's file. A wrong guess costs more than a 1-minute question.

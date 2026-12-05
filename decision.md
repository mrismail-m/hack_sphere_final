# Decision log

> Every design decision that a teammate or coding agent could otherwise get wrong is recorded here. **Coding agents must follow accepted decisions and must not silently change them.** To change one, add a new entry that supersedes it (see "How to add a decision") and tell the team.
> Related: [requirements.md](./requirements.md) · [architecture.md](./architecture.md) · [plan.md](./plan.md)

Status values: **Accepted** (follow it) · **Open** (needs a team answer; use the stated default until then) · **Superseded by D-xxx**.

---

## How to add a decision
1. `git pull --rebase origin main` first (this file is shared).
2. Append a new entry at the bottom with the next number, using the template below. Never edit or delete an old entry; mark it `Superseded by D-xxx` instead.
3. Commit as `[decision] D-0xx short title`, then push to `main` straight away.

```
## D-0xx Title
- Status: Accepted | Open
- Date / by: 2026-12-05, <name>
- Context: why this came up (1–2 lines)
- Decision: what we do
- Alternatives: what we rejected and why
- Consequences: what this forces elsewhere (files, tests, demo)
```

---

## Index
| ID | Decision | Status |
|---|---|---|
| D-001 | No agent framework; code-owned state machine | Accepted |
| D-002 | Models per input type, with fallback chain | Accepted |
| D-003 | Money in integer paisa; all math in `domain/` | Accepted |
| D-004 | Extraction schema has no money/approval fields | Accepted |
| D-005 | SQLite (WAL) + SQLModel, single uvicorn worker | Accepted |
| D-006 | Real WhatsApp via Meta Cloud API; Twilio + `/sim` fallbacks behind one adapter interface | Accepted |
| D-007 | One process, one port: React built and served by FastAPI | Accepted |
| D-008 | SSE for live updates; REST is the source of truth | Accepted |
| D-009 | Urdu PDF via HTML + Playwright Chromium, Noto Nastaliq | Accepted |
| D-010 | Custom SQLite trace table; tokens only from provider usage | Accepted |
| D-011 | Stock deducted at confirmation; edits move deltas | Accepted |
| D-012 | Bulk price applies to all units once the SKU total meets the threshold | Accepted |
| D-013 | Edits before packing apply immediately; v2 has Theek hai/Undo | Accepted (revisit) |
| D-014 | Any customer edit at `packed` or later is blocked → owner | Accepted |
| D-015 | Board column mapping of internal states | Open |
| D-016 | Duplicate window 120 s; transport vs business duplicates | Accepted |
| D-017 | New numbers: credit limit 0 → any credit order goes to owner | Accepted |
| D-018 | Risk thresholds are tunable defaults in config | Accepted |
| D-019 | Confirmation only by Confirm tap or pure "haan/ok" text | Accepted |
| D-020 | Interactive buttons/lists on Meta; numbered text elsewhere | Accepted |
| D-021 | Post-generation reply validator on every reply | Accepted |
| D-022 | Escalation triggers: human request, 3 clarifications, negative sentiment | Accepted |
| D-023 | Owner identity = dashboard login, never a WhatsApp number | Accepted |
| D-024 | Privacy: minimal data to LLMs; masked phones; Groq ZDR | Accepted |
| D-025 | Hard freeze 1:15 PM; submit by 1:00 PM | Open (confirm with organizers) |
| D-026 | Push and pull to `main` only, after every task | Accepted |
| D-027 | Three-person ownership split by folder | Accepted |
| D-028 | Rounding: half-up per line to whole rupees | Accepted |
| D-029 | `ser` = 1000 g by default, always confirmed | Accepted |
| D-030 | Pre-event work limited to accounts and installs | Open (confirm with organizers) |

---

## D-001 No agent framework; code-owned state machine
- Status: Accepted · 2026-12-05, team
- Context: the brief calls the system "agentic", but the workload is a fixed pipeline, and every member must be able to explain it.
- Decision: plain Python + Pydantic + provider SDKs (`groq`, `google-genai`). One structured-output LLM call per message; a hand-written order/conversation FSM decides everything else ("LLM proposes, code disposes").
- Alternatives: LangGraph, Google ADK, OpenAI Agents SDK (LLM drives the loop, harder to explain); PydanticAI/Instructor (optional helpers only).
- Consequences: no LLM tool-calling loop; deterministic functions show as 0-token spans in the trace.

## D-002 Models per input type, with fallback chain
- Status: Accepted · 2026-12-05, team
- Decision:
  - Text: Groq `openai/gpt-oss-20b` (strict JSON schema) → `openai/gpt-oss-120b` → Gemini `gemini-3.5-flash-lite` → template/owner.
  - Voice: Gemini audio (`gemini-3.8-flash`) in parallel with Groq `whisper-large-v3` (`language=ur`, `verbose_json`); local faster-whisper `small` int8 only as offline last resort.
  - Photo: Gemini `gemini-3.5-flash-lite` vision → Groq `qwen/qwen3.8-27b`.
- Consequences: all model IDs in `.env`; re-check them with the list endpoints in the first 20 minutes (IDs churned in 2026). Do not use Groq Llama 3.3/3.1 (deprecated).

## D-003 Money in integer paisa; all math in `domain/`
- Status: Accepted
- Decision: all amounts are `int` paisa; quantities are integer base units (g, ml, pieces, packs). `Decimal` from strings when parsing. No floats for money. `domain/` never imports an LLM client.

## D-004 Extraction schema has no money/approval fields
- Status: Accepted
- Decision: the LLM schema (arch §4) has no price, discount, total, balance, approval or status field. `stated_amount_rs` is a claim used only for risk routing.
- Consequences: prompt injection like "100% discount" has nowhere to go.

## D-005 SQLite (WAL) + SQLModel, single uvicorn worker
- Status: Accepted
- Decision: `data/app.db` (gitignored), `PRAGMA journal_mode=WAL; busy_timeout=5000`; confirmation/edit writes in one `BEGIN IMMEDIATE` transaction; append-only ledger, stock moves, audit log; immutable order versions ≥ 1.

## D-006 Real WhatsApp via Meta Cloud API; fallbacks behind one adapter interface
- Status: Accepted
- Decision: Meta Cloud API test number + System User permanent token + ngrok static dev domain is primary. Twilio Sandbox is secondary. `/sim` web chat is the last resort. All three produce `IncomingMessage` and consume `OutgoingMessage` (contracts in `agents.md`). Selected by `CHANNELS` env var.
- Alternatives: Baileys/whatsapp-web.js (ban risk, no signed webhooks, no interactive messages).

## D-007 One process, one port
- Status: Accepted
- Decision: `npm run build` output served by FastAPI; one uvicorn process on port 8000; one ngrok tunnel.

## D-008 SSE for live updates
- Status: Accepted
- Decision: `GET /api/events` (FastAPI native SSE ≥ 0.135, else `sse-starlette`). Events only tell the client to refetch (TanStack Query invalidation); 5 s polling fallback.

## D-009 Urdu PDF via HTML + Playwright
- Status: Accepted
- Decision: Jinja2 HTML → Playwright Chromium `page.pdf()` with bundled Noto Nastaliq Urdu; fallbacks Noto Naskh Arabic → fpdf2 + uharfbuzz → browser Print to PDF. Never `arabic-reshaper` + `python-bidi` for Nastaliq.

## D-010 Custom trace table; real tokens only
- Status: Accepted
- Decision: `traces` + `spans` tables, Trace tab in the dashboard. Token columns come only from provider usage fields; raw usage JSON stored verbatim; "not reported" where absent; code steps "0 tokens". Langfuse optional and never required.

## D-011 Stock deducted at confirmation
- Status: Accepted
- Decision: `order_confirm` stock move at confirmation; each edit writes one `order_edit` move per changed SKU (`old − new`); cancel/reject reverses. Drafts only soft-check stock.

## D-012 Bulk pricing on all units
- Status: Accepted
- Decision: once a SKU's total quantity in the order meets the threshold, the bulk price applies to every unit (12 kg rice = 12 × 300). Recomputed when an edit crosses the threshold either way.

## D-013 Edits before packing apply immediately; v2 has Theek hai/Undo
- Status: Accepted (revisit if judges or team object)
- Context: the brief says update lines, recalculate and send v2. The UX research says amount changes should get explicit approval.
- Decision: the customer asked for the change, so v2 is created at once and sent with `[✅ Theek hai] [↩️ Undo]`. No reply means v2 stands. Undo creates v3 equal to v1. If the edit fails stock/credit checks, ask one question instead.
- Alternative: require a fresh Confirm before v2 takes effect (safer, slower demo).

## D-014 Edits at `packed` or later are blocked
- Status: Accepted
- Decision: any customer edit/cancel in `packed`, `out_for_delivery`, `delivered` leaves the order unchanged and creates an `EDIT_AFTER_PACKED` decision with the requested change; the customer is told the owner will decide.

## D-015 Board column mapping
- Status: **Open**. Use the default below until the team decides.
- Default (in architecture §5.2): **New** = `confirmed` (ready to pack) + `draft`; **Needs clarification** = `needs_clarification`, `awaiting_confirmation`, `owner_review`; **Packed** = `packed`, `out_for_delivery`; **Delivered** = `delivered`.
- Alternative: put `draft` and `awaiting_confirmation` under **New** and keep only bot/owner questions under Needs clarification.
- Owner of the decision: Ismail (UI).

## D-016 Duplicate window and types
- Status: Accepted
- Decision: business duplicate = same customer + same content hash (after matching) / raw-text hash / media hash within **120 s** (brief says 2 min; sample says 90 s, inside). Ask, don't drop. Transport duplicate = same provider message ID → drop silently.

## D-017 New-number credit
- Status: Accepted
- Decision: unknown numbers get `credit_limit=0`, `customer_type=household`. Any credit request → owner decision (`NEW_NUMBER_CREDIT`, plus `HIGH_VALUE_CREDIT` above threshold). Never auto-extend credit.

## D-018 Thresholds are tunable defaults
- Status: Accepted
- Decision: `config/thresholds.yaml` (arch §10): household max 20 kg, wholesale 500 kg; high-value credit Rs 10,000 / Rs 50,000; confidence 0.6/0.7; max 3 clarifications; "did you mean" ≥ 0.8 similarity and ≥ 0.1 lead. Tuned on `tests/eval_messages.csv`, never hardcoded.

## D-019 Confirmation gate
- Status: Accepted
- Decision: confirm only on a Confirm button tap for the current summary or text where `is_pure_confirmation()` is true. "Haan but…" is an edit. No timeout counts as yes.

## D-020 Interactive messages
- Status: Accepted
- Decision: Meta reply buttons (≤ 3, ≤ 20 chars) and list messages (≤ 10 rows, 24-char titles, 72-char descriptions); IDs `q{pending_question_id}:{option}`. Taps never go to the LLM. Twilio/fallback → numbered text. No WhatsApp Flows.

## D-021 Post-generation reply validator
- Status: Accepted
- Decision: every outgoing reply is checked against the facts for 8 failure modes (arch §6). LLM phrasing gets ≤ 3 correction laps, then the template. `PHRASING_ENABLED=false` by default (templates only).

## D-022 Escalation triggers
- Status: Accepted
- Decision: human request, `clarification_count ≥ 3`, or negative sentiment → owner decision with the full redacted transcript and current draft.

## D-023 Owner identity
- Status: Accepted
- Decision: privileged actions exist only as JWT-protected dashboard endpoints (PIN login). No WhatsApp message, even from the owner's phone, can approve, change balances or mark orders.

## D-024 Privacy
- Status: Accepted
- Decision: LLMs get scrubbed text, last 6 redacted turns, candidate item names, customer type and the pending question only. Phones masked (`+92-300-***-0192`), pseudonymous IDs in traces, consent/bot-disclosure notice on first contact, media deleted after 24 h. Enable Groq Zero Data Retention. Demo with seed data (Gemini free tier may use data).

## D-025 Freeze time
- Status: **Open**. Confirm with the organizers at check-in.
- Default: hard freeze **1:15 PM** (schedule says "No changes after this"; disqualification box says 1:25 PM). Aim to push the final commit by **1:00 PM**. Build window read as 10:00 AM–1:00 PM ("10:00 PM" is a typo).

## D-026 Git workflow
- Status: Accepted
- Decision: everyone (and every coding agent) works on `main` only. `git pull --rebase origin main` before starting a task and before pushing; push after **every** finished task. No other branches, no force pushes. Full rules in `agents.md`.

## D-027 Ownership split
- Status: Accepted
- Decision: Adeel = pipeline/LLM/trace/replies/outputs; Ubaid = data model/importer/domain engine; Ismail = UI + WhatsApp channels + owner API + SSE. Folder ownership table in `agents.md`; tasks in `tasks.md`.

## D-028 Rounding
- Status: Accepted
- Decision: each line rounded half-up to whole rupees (`ROUND_LINE_TO=100` paisa); total = sum of rounded lines; rule printed on the invoice ("paao cheeni" Rs 38.75 → Rs 39).

## D-029 `ser`
- Status: Accepted
- Decision: `SER_GRAMS=1000` (traditional ≈ 933 g), always confirmed with the customer; `maund` = 40 ser, wholesale only.

## D-030 Pre-event work
- Status: **Open**. Confirm with the organizers.
- Default: before 10:00 only accounts, keys, installs and test media (Meta app/token/allow-list, Twilio sandbox, ngrok, Playwright, fonts). All application code is written inside the build window.

## D-031 TurnContext carries the customer's raw text
- Status: Accepted
- Date / by: 2026-12-05, Ubaid
- Context: the confirmation gate (D-019) must check that a text reply is a *pure* confirmation ("haan", "ok") and not "haan lekin rice 5 kg". `Extraction.transcript` is null for text messages, so the domain never saw the words.
- Decision: `TurnContext` gains an optional `raw_text: str | None = None` (the customer's text, or the voice/photo transcript). The orchestrator fills it. Domain code only reads it; it never goes to an LLM from `domain/`.
- Alternatives: rely on the LLM's `answer_to_pending.kind == "yes"` only (rejected: "yes, but…" would confirm the wrong basket).
- Consequences: Adeel's orchestrator sets `raw_text` when building `TurnContext`. Without it, a text "haan" still confirms only when the extraction has no lines and no edits.

## D-032 Live provider smoke test
- Status: Accepted
- Date / by: 2026-12-05, Adeel
- Verified with Groq 1.7.0 and google-genai 3.7.0 using synthetic practice text, audio and a list image.
- Groq: `openai/gpt-oss-20b` and `openai/gpt-oss-120b` returned strict `Extraction` JSON through Chat Completions. Usage came from `prompt_tokens`, `completion_tokens`, `total_tokens` and optional `completion_tokens_details.reasoning_tokens`.
- Groq Whisper: `whisper-large-v3` accepted the Ogg/Opus fixture and returned duration. The transcription response did not report tokens.
- Gemini: `gemini-3.5-flash-lite` returned structured results for Ogg/Opus and JPEG using `response_json_schema` and `response_mime_type="application/json"`. Usage came from `usage_metadata.prompt_token_count`, `candidates_token_count` and `total_token_count`. The `gemini-3.8-flash` audio call timed out on this run, and the Flash-Lite fallback completed it.
- Remaining live check: repeat with a team-recorded WhatsApp note and a photo of an actual handwritten list.

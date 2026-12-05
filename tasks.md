# tasks.md: parallel task division (Adeel · Ubaid · Ismail)

> Everyone uses coding agents. Start each agent session with: *"Read agents.md and follow it exactly. Your task is <TASK-ID> from tasks.md."*
> **After every task: run the checks, tick the box, commit `[TASK-ID] …`, `git pull --rebase origin main`, `git push origin main`.** Only `main`. Details: [agents.md §2](./agents.md#2-git-workflow-pull-and-push-after-every-task-mandatory).
> Timeline and milestone gates: [plan.md](./plan.md). Requirement IDs: [requirements.md](./requirements.md). Design: [architecture.md](./architecture.md).

## Who owns what (summary; full table in agents.md §3)

| Person | Area | Folders |
|---|---|---|
| **Ubaid** | Data model, importer/seed, the whole deterministic **domain engine** (units, matching, memory, pricing, stock, credit, ledger, risk, questions, confirmation gate, FSM, versions, owner actions, dashboard read models) | `backend/app/{main.py,config.py,db.py,models/,importer/,cli.py,domain/}`, `seed/`, `config/{thresholds,units}.yaml` |
| **Adeel** | **LLM pipeline** (STT, OCR, language detection, extraction, LLM router), orchestrator, safety (redact/injection/ratelimit/audit), **trace**, reply templates + validator, **PDF invoices and exports** | `backend/app/{llm/,pipeline/,safety/,trace/,replies/,outputs/}`, `config/few_shots.yaml`, `static/fonts/`, `scripts/` |
| **Ismail** | **All UI** (React dashboard + `/sim` chat) and **WhatsApp agent integration** (Meta + Twilio + sim adapters, media download, interactive buttons/lists, outbound pacing), owner API + auth, SSE | `frontend/`, `backend/app/{channels/,owner/,events/}`, `design.md` |

Why this split runs in parallel: the three areas meet only at the **contracts** in agents.md §4 (`IncomingMessage`/`OutgoingMessage`, `Extraction`, `domain/engine.py`, `ReplyPlan`, tracer, `publish`). Each person ships their contract + a stub in task 1 (by 10:20), then nobody waits on anybody.

## Milestones (gates everyone checks together)

| ID | Time | Gate (all must be true) |
|---|---|---|
| **M0** | 10:20 | App boots (`uvicorn backend.app.main:app`), `/health` 200, all contracts + stubs pushed, DB tables created, seed CSVs present, Meta webhook verified via ngrok, LLM smoke test prints real usage from Groq and Gemini, frontend shell served by FastAPI |
| **M1** | 11:15 | **Text vertical slice on `/sim`:** a text order from the seeded existing customer → one question (substitute) as buttons → tap → confirmation summary → Confirm → order `confirmed` with the correct total from seed data, visible on the Board within 1 s, trace shows LLM spans with real tokens + code spans with 0 tokens |
| **M2** | 12:05 | **All 4 judging parts work on `/sim`** (requirements.md JT-1…JT-4): voice + photo, history reference confirmed, units, substitute, v2 edit with highlighted PDF, packed edit blocked → decision, risk batch (qty sanity, unit conflict, duplicate, new-number credit, complaint), decision queue approve/correct, EN/UR PDF, stock + ledger exports |
| **M3** | 12:35 | Same sequence on **real WhatsApp phones** (buttons, voice, photo, PDF document), Twilio/sim switch tested, 3-minute demo timed once, judges' "new data" import tested with a modified catalog |
| **M4** | 12:50 | Bug fixes only since M3; full rehearsal on reset DB; `pytest -q` green; `git status --porcelain` empty; final commit pushed; submit link + hash by **1:00** |

Status legend: `[ ]` todo · `[~]` in progress (put your name) · `[x]` done (pushed).

---

## Ubaid: data model + domain engine

### U1 · Skeleton, models, shared files, domain stub (M0, 10:00–10:20)
- [x] **Files:** `backend/app/{__init__,main,config,db}.py`, `backend/app/models/*.py`, `backend/app/domain/engine.py` (stub), `backend/app/domain/queries.py` (stub), `.gitignore`, `requirements.txt`, `.env.example`, `seed/{products,customers,order_history}.csv`, `config/{thresholds,units}.yaml`, `tests/conftest.py`.
- **Do:**
  - FastAPI app with lifespan creating `data/`, `outputs/`, `logs/`, DB init (WAL pragmas, arch §3).
  - `/health` returns DB OK and git SHA.
  - `main.py` registers routers from `channels`, `owner`, `events`, `trace`, `outputs` modules if they exist (try/except import, so stubs can land in any order).
  - Static mount for `frontend/dist` if present (SPA fallback, API routes first).
  - **All tables from architecture §3** (including `traces`, `spans`, `decisions`, `pending_questions`, `processed_messages`, `messages`, `audit_log`, `settings`, `imports`).
  - `.gitignore` from README §6.
  - `requirements.txt` from README §5.2.
  - `.env.example` with every variable from architecture §17.1.
  - Seed CSVs from README §5.8 (data files only).
  - `engine.py` stub implementing the contract signatures (returns `ReplyPlan("echo", {...})`).
  - `queries.py` stub returning empty structures.
- **Acceptance:** `uvicorn backend.app.main:app --port 8000` boots; `curl localhost:8000/health` → 200 with `git_sha`; `data/app.db` created with all tables; running the app leaves `git status --porcelain` empty; `pytest -q` runs (even with 0 tests).
- **Refs:** ENG-1, DQ-4, D-005, D-007.

### U2 · Importer + seed CLI (M1, 10:20–10:40)
- [x] **Files:** `backend/app/importer/{loader,schemas}.py`, `backend/app/cli.py`, `tests/test_domain_importer.py`.
- **Do:**
  - Loader per architecture §17.2: CSV/XLSX/JSON, `dtype=str`, header normalization + synonyms, row validation with error report.
  - Parse bulk rule text ("10+ kg: Rs 300/kg", "None (Rs 30/egg)"), stock strings ("45 kg", "0 packs", "15 dozen") and phone normalization to E.164.
  - Opening balance → ledger `opening` entry; `days_ago` history → delivered v1 orders; derive `group_key` from shared aliases; atomic swap.
  - CLI `seed`, `import <dir>`, `reset-demo`, `reset-customer <phone>`.
- **Acceptance:**
  - `python -m backend.app.cli seed` loads 6 products, 1 customer with balance Rs 1,200 (from ledger) and 1 historical order.
  - A test copies `seed/products.csv`, changes one price and stock, imports it, and asserts the new values (proves no hardcoding).
  - A malformed row gives a row error, not a crash.
- **Refs:** ENG-1, FR-2.1, FR-4.4.

### U3 · Units + Roman Urdu normalizer (M1, 10:20–10:45)
- [x] **Files:** `backend/app/domain/{units,normalizer}.py`, `config/units.yaml`, `tests/test_domain_units.py`.
- **Do:** everything in architecture §8 (fraction words, number words, Urdu/Arabic-Indic digits, kilo/gram/litre/paao/darjan/ser/maund, pack words from `pack_sizes`, dozen vs piece) and §7.1 (normalizer, phonetic key, postposition stripping, Urdu-script alias map). Return a base quantity plus conflict/ambiguity flags.
- **Acceptance (pytest):**
  - Conversions: `dedh dozen` → 18 pcs · `paao` → 250 g · `aadha kilo` → 500 g · `sawa kilo` → 1250 g · `paune do kilo` → 1750 g · `dhai sau gram` → 250 g · `۲ kg` → 2000 g.
  - Conflicts and ambiguity: bare `2` for a dozen-SKU → 2 pcs + `UNIT_CONFLICT` · `ser` → `UNIT_AMBIGUOUS`.
  - Normalizer: `cheeni/chini/cheenee` share a phonetic key; `doodh wala` → `doodh`.
- **Refs:** FR-2.4, FR-6.2, RB-1 (4 marks).

### U4 · Matching + memory (M1, 10:45–11:05)
- [x] **Files:** `backend/app/domain/{matching,memory}.py`, `tests/test_domain_matching.py`.
- **Do:**
  - 3-stage candidates and hybrid score per architecture §7.2–7.3 (embeddings optional, skip for now).
  - Decision rule §7.5: auto-select / silent pick / ask with prices / "did you mean" ≥ 0.8 similarity and ≥ 0.1 lead.
  - `repeat_last`, `repeat_usual`, line-level history ref §7.4.
  - Implement `candidate_names()` and `vocabulary_terms()` from the contract.
- **Acceptance (pytest, data from seed files):**
  - The seeded customer + "chawal" → RICE-01 auto-selected, no question.
  - A new customer + "chawal" → ask with both prices.
  - History ref "doodh" for the seeded customer → MILK-01, qty 1 pack.
  - An item not in the catalog → `UNKNOWN_ITEM` with catalog options.
  - `candidate_names` never returns prices.
- **Refs:** FR-2.2, FR-3.x, RB-2.

### U5 · Pricing, stock, credit, ledger (M1, 10:45–11:05)
- [x] **Files:** `backend/app/domain/{pricing,stock,credit,ledger}.py`, `tests/test_domain_pricing.py`.
- **Do:** architecture §9.1 rules. Integer paisa, bulk on all units (D-012), piece pricing, half-up line rounding (D-028), substitute diff, stock = Σ moves, credit check, ledger entries + balance derivation.
- **Acceptance (pytest):**
  - The seed scenario totals Rs 1,450: rice 2 kg + 1.5 dozen eggs + 1 Tarang. Credit after it is 2,650 ≤ 5,000.
  - Bulk: rice 12 kg → Rs 3,600 and 8 kg → Rs 2,560.
  - Rounding: 250 g sugar → Rs 39.
  - Substitute diff Tarang vs Olper's = −Rs 20.
  - Stock after confirming: rice 43 kg, eggs 162 pcs, Tarang 23.
- **Refs:** FR-4.x, ENG-3, RB-3.

### U6 · Questions, confirmation gate, FSM, engine for new orders + board query (M1, 11:05–11:15, finish by M1)
- [x] **Files:** `backend/app/domain/{questions,confirm,fsm,versions,engine,queries}.py`, `tests/test_domain_flow.py`.
- **Do:**
  - Issue queue + priority (arch §10 one-question policy).
  - `pending_questions` with option IDs `q{id}:{key}`.
  - `is_pure_confirmation()` (D-019).
  - Order/conversation transitions (arch §5) with the confirmation transaction: v1 lines, `order_confirm` stock moves, ledger credit sale.
  - Real `handle_extraction` (new order path) and `handle_interactive`. Return `ReplyPlan`s using the **template key registry** below.
  - `code_span` calls for each step and `DomainEvent`s.
  - `get_board()` per D-015.
- **Acceptance (pytest, end-to-end without LLM):**
  - Build an `Extraction` for the seeded customer (rice, eggs, history milk). The first plan is `ask_substitute` with 2 options; tapping yes gives `confirm_summary` with total 145000 paisa; Confirm → order `confirmed` v1, stock and ledger as U5.
  - "haan lekin rice 5 kg" is not a confirmation.
  - Never more than one `ask_*` plan per result.
- **Refs:** FR-0.x, FR-2.3, FR-4.1, RB-4 (one question).

### U7 · Risk engine (M2, 11:15–11:40)
- [x] **Files:** `backend/app/domain/risk.py`, `tests/test_domain_risk.py`.
- **Do:**
  - Every flag in architecture §10: QTY_SANITY (per customer type), EXCEEDS_STOCK, OUT_OF_STOCK, UNIT_CONFLICT, UNIT_AMBIGUOUS.
  - DUPLICATE_SUSPECT: content/raw-text/media hash, 120 s window.
  - NEW_NUMBER_CREDIT, HIGH_VALUE_CREDIT, CREDIT_LIMIT_EXCEEDED.
  - COMPLAINT (links the recent order containing the item), PRICE_DISPUTE, GENERAL_QUESTION/OUT_OF_SCOPE, HUMAN_REQUESTED, CLARIFICATION_CAP, NEGATIVE_SENTIMENT, LOW_CONFIDENCE, UNKNOWN/AMBIGUOUS_ITEM, INJECTION_SUSPECT passthrough.
  - Thresholds come from `config/thresholds.yaml` only. Owner-routed flags create `decisions` rows plus a `holding_owner` plan.
- **Acceptance (pytest; messages expressed as `Extraction` objects or loaded from `seed/practice`):**
  - Household sugar 500 kg → `ask_qty_sanity` suggesting 5 kg.
  - Wholesale 500 kg → `ask_exceeds_stock` offering 120 kg.
  - Same basket twice within 90 s → `ask_duplicate`, one order.
  - Unknown number with 18,000 on credit → one decision with both credit flags.
  - Complaint about eggs → decision linked to the last order with EGG-01.
  - All thresholds are changeable via yaml without a code change.
- **Refs:** FR-6.x, RB-4 (20 marks, tie-break #1).

### U8 · Edits, versions, packed blocking, Undo (M2, 11:40–12:00)
- [x] **Files:** `backend/app/domain/{versions,engine,fsm,stock,ledger}.py`, `tests/test_domain_edits.py`.
- **Do:**
  - Edit ops (remove, set_quantity, add, replace, change_delivery) for draft (in place) and confirmed (v+1).
  - Per-SKU diff; re-price changed lines only (bulk re-check); stock delta moves; ledger reversal + repost; `v2_diff` plan with Theek hai/Undo (D-013); Undo → v3.
  - `packed`/`out_for_delivery`/`delivered` → `EDIT_AFTER_PACKED` decision, order unchanged (D-014).
  - Cancel paths.
- **Acceptance (pytest):**
  - "Rice 5 kg + remove eggs" on the confirmed seed order → v2 total Rs 1,870, diff lists changed rice and removed eggs, Tarang unchanged.
  - After v2: stock rice 40 kg, eggs 180 pcs; balance 3,070.
  - Mark packed → delivery change → order unchanged, decision created, `edit_blocked_packed` plan.
  - Undo returns totals to v1.
- **Refs:** FR-5.x, RB-3 (8 marks).

### U9 · Owner actions + correction learning + read models (M2, 12:00–12:05, finish in M3 if needed)
- [x] **Files:** `backend/app/domain/{engine,matching,queries}.py`, `tests/test_domain_owner.py`.
- **Do:**
  - `owner_approve/correct/reject`, `set_order_status` (guarded transitions, audit row via `safety/audit.py` when available).
  - Correction → alias rows (+1 / −1, customer scope, promotion to global after 2 customers) + `corrections` row.
  - Queries `get_order_detail`, `list_decisions` (with redacted transcript + draft), `get_stock`, `get_daily_summary`.
- **Acceptance:**
  - Correcting a match then replaying the same extraction gives `match_method=owner_alias` with no question.
  - Approve on a new-number credit decision → order proceeds to confirmation.
  - `get_stock` shows MILK-01 as OUT.
- **Refs:** FR-7.4–7.6, RB-2 (3 marks), RB-5.

### U10 · Practice data, eval file, threshold tuning, new-data drill (M3, 12:05–12:35)
- [x] **Files:** `seed/practice/*.jsonl` (input data only), `tests/eval_messages.csv`, `tests/test_eval.py`, `config/thresholds.yaml`.
- **Do:**
  - Write ~30 team-authored eval messages (typos, Roman Urdu variants, units, "haan but…", anger, human request).
  - Put the brief's practice scenarios as **data** in `seed/practice/` for `cli replay`.
  - Tune thresholds.
  - Run the full JT-1…JT-4 sequence on `/sim` with Adeel and Ismail.
  - Import a modified catalog via the Data page and re-run.
- **Acceptance:** eval script prints pass rate; the full sequence passes on `/sim`; no brief sentence appears under `backend/app/` (`grep -ri "kharab niklay\|pichli baar liya\|500 kg cheeni" backend/app` → nothing).
- **Refs:** ENG-1, DQ-1, M3.

### U11 · Freeze support (M4, 12:35–12:50)
- [ ] Only bug fixes in your files; run `pytest -q`; `cli reset-demo`; confirm `git status --porcelain` empty after a full rehearsal.

---

## Adeel: LLM pipeline, trace, replies, outputs

### A1 · LLM smoke tests + contracts + stubs (M0, 10:00–10:20)
- [ ] **Files:** `scripts/smoke_llm.py`, `backend/app/pipeline/schemas.py`, `backend/app/pipeline/orchestrator.py` (stub), `backend/app/trace/tracer.py` (no-op stub), `backend/app/replies/render.py` (stub), `decision.md` (append D-031 with verified model IDs/SDK shape).
- **Do:**
  - Smoke script: list Groq and Gemini models; one Groq strict `json_schema` call with the `Extraction` schema; one Gemini call with audio bytes and one with an image, each with the schema; print raw usage objects.
  - Record the working model IDs, the google-genai parameter style (`response_schema` vs `response_format`), the usage field names, and whether Groq Whisper accepts a WhatsApp `.ogg`.
  - Schemas exactly as architecture §4.
  - Stubs per agents.md §4: orchestrator calls `engine.handle_extraction` stub → `render` → `outbound.send`.
- **Acceptance:** `python scripts/smoke_llm.py` prints usage from both providers; `from backend.app.pipeline.schemas import Extraction` works; the D-031 entry is pushed; `.env.example` model IDs updated (append-only) if they differ.
- **Refs:** ENG-2, DQ-3, D-002.

### A2 · LLM clients + router (M1, 10:20–10:45)
- [ ] **Files:** `backend/app/llm/{gemini_client,groq_client,router}.py`, `tests/test_pipeline_router.py`.
- **Do:**
  - Async clients with timeouts and SDK `max_retries=0`.
  - Usage capture (raw JSON + parsed fields) and Groq `x-ratelimit-*` headers.
  - Circuit breaker (2 failures/429 → open); error classes (5xx/timeout → fallback; 401/403 → provider disabled until restart).
  - Fallback chain from D-002; hard cap of 3 attempts per message; extraction cache by message hash.
- **Acceptance:** with fake clients, tests show the fallback order, the breaker opening, and the 3-attempt cap; a real call writes a span with real token numbers once the tracer lands.
- **Refs:** ENG-2, ENG-4, arch §6 stage 9, §16.

### A3 · Text extraction + language detection + input safety (M1, 10:45–11:05)
- [ ] **Files:** `backend/app/pipeline/{extract,langdetect}.py`, `backend/app/pipeline/prompts/*`, `config/few_shots.yaml`, `backend/app/safety/{redact,injection,ratelimit}.py`, `tests/test_pipeline_extract.py`.
- **Do:**
  - Fixed-size system prompt; context block (state, pending question, last 6 redacted turns); 3–5 **team-written** few-shots (no brief sentences); top-K `candidate_names()` and owner aliases.
  - Strict schema, one repair retry, semantic validation.
  - Language detection: Unicode script + Roman Urdu lexicon + LLM label.
  - Redact phones/CNIC.
  - Injection regex → `INJECTION_SUSPECT` flag.
  - Per-pid token-bucket rate limit.
- **Acceptance:**
  - A team-written text like "bhai do kilo chini aur ek darjan ande bhej do" → `Extraction` with 2 lines, `raw_span` filled, `null` where unclear.
  - A phone number in the text is scrubbed before the LLM call (assert on the prompt).
  - Span has provider tokens.
- **Refs:** FR-1.1, FR-1.4, FR-1.5, NFR-4.

### A4 · Orchestrator (real) (M1, 11:05–11:15)
- [ ] **Files:** `backend/app/pipeline/{orchestrator,ingest,media}.py`, `backend/app/trace/tracer.py` (real), `tests/test_pipeline_orchestrator.py`.
- **Do:**
  - Run the stages in architecture §6: transport dedupe (`processed_messages` INSERT OR IGNORE), rate limit, per-customer `asyncio.Lock`, `resolve_customer`, consent/bot-disclosure notice on first contact.
  - Interactive path goes to `handle_interactive` without the LLM.
  - Media validation (size/magic/EXIF strip), extraction, engine call, `render`, `outbound.send`, `publish(events)`, finalize the trace.
  - Re-enqueue unprocessed messages at startup.
  - Real tracer writing `traces`/`spans`.
- **Acceptance:** **M1 gate passes** together with Ubaid and Ismail; the same `provider_msg_id` twice → second dropped with a `TRANSPORT_DUPLICATE` span; the trace for one message lists ingest → extract (tokens) → domain steps (0 tokens) → reply → send.
- **Refs:** ENG-4, FR-6.3 (transport), M1.

### A5 · Templates, render, reply validator (M1–M2, 11:15–11:35)
- [x] **Files:** `backend/app/replies/{templates,render,validator,phrasing}.py`, `tests/test_replies.py`.
- **Do:**
  - Every key in the template key registry (below), in Roman Urdu (default), English and Urdu, using WhatsApp formatting (arch §12.1, §14.2).
  - Options → buttons (≤ 3) / list (4–10), enforcing all Meta length limits.
  - 8-check validator against `facts` (arch §6); optional phrasing behind `PHRASING_ENABLED` with 3 laps.
- **Acceptance:**
  - Every template renders within the limits (unit test per key).
  - Validator catches an injected wrong price and a premature "confirmed" in tests.
  - `confirm_summary` shows `Confirm Rs 1,450` as the first button for the seed scenario facts.
- **Refs:** FR-0.1, FR-8.2, D-020, D-021.

### A6 · Voice pipeline (M2, 11:15–11:40)
- [ ] **Files:** `backend/app/pipeline/stt.py`, `backend/app/llm/local_stt.py`, `tests/test_pipeline_stt.py`.
- **Do:**
  - Gemini audio → `Extraction` with transcript, in parallel (`asyncio.gather`) with Groq `whisper-large-v3` (`language=ur`, `verbose_json`, vocabulary prompt from `vocabulary_terms()`).
  - `stt_conf` from logprobs; Devanagari check + re-run; ffmpeg WAV fallback on 400; local faster-whisper behind `LOCAL_STT_ENABLED`.
  - Whisper duration recorded as audio seconds, tokens "not reported".
- **Acceptance:**
  - A team-recorded Roman Urdu voice note (in `seed/practice/media/`) → transcript + lines + `language` in the trace, two STT spans.
  - Killing Gemini (bad key) still yields an order via the Whisper + text path.
- **Refs:** FR-1.2, RB-1 (6 marks).

### A7 · Photo OCR (M2, 11:40–11:55)
- [ ] **Files:** `backend/app/pipeline/ocr.py`, `tests/test_pipeline_ocr.py`.
- **Do:** Gemini Flash-Lite vision with `raw_line, script, item, quantity, unit, brand, confidence, illegible` ("transcribe then structure"); EXIF-rotate + resize; Groq qwen fallback; an illegible line becomes one question.
- **Acceptance:** a team-written handwritten list photo (in `seed/practice/media/`) → raw lines + structured items in the trace; a blurred line → `OCR_ILLEGIBLE` flag.
- **Refs:** FR-1.3, RB-1 (6 marks).

### A8 · PDF invoices EN/UR + v2 highlighting (M2, 11:35–12:00)
- [x] **Files:** `backend/app/outputs/{invoice.py,templates/invoice.html,api.py}`, `static/fonts/*` (Noto Nastaliq Urdu, Noto Naskh Arabic, OFL.txt), `tests/test_outputs_invoice.py`.
- **Do:**
  - Jinja2 template with `lang`/`dir` (arch §14.1); Playwright Chromium warm browser in lifespan; `document.fonts.ready`.
  - v2 diff styling (removed red strike, added green, changed yellow, total delta); fpdf2 fallback.
  - Routes `/api/invoices/{order_id}/v{n}.pdf?lang=` and an HTML preview.
  - Hand `render_invoice` to the orchestrator for `attach_invoice`.
- **Acceptance:** v1 and v2 PDFs for the seed scenario exist in EN and UR; Urdu text shows joined Nastaliq (manually open once; a screenshot in the commit body is fine); file names `INV-<order>-v2-ur.pdf`; nothing written outside `outputs/`.
- **Refs:** FR-5.3, FR-8.1, RB-5 (7 marks).

### A9 · Exports + trace API (M2, 11:55–12:05)
- [x] **Files:** `backend/app/outputs/exports.py`, `backend/app/trace/api.py`, `tests/test_outputs_exports.py`.
- **Do:**
  - `stock_*.xlsx/.csv` and `ledger_*.xlsx` (Sales, Credit ledger with running balance, Summary) + CSV `utf-8-sig` (arch §14.3–14.4).
  - Trace API: `GET /api/traces`, `GET /api/traces/{id}` (spans with raw usage), `GET /api/traces/export.jsonl`.
- **Acceptance:** after the seed scenario, the ledger shows opening 1,200 → 2,650 → reversal/repost → 3,070; the stock sheet marks Olper's OUT; the trace export contains real token numbers and masked phones only.
- **Refs:** FR-8.3, FR-8.4, ENG-4.

### A10 · Prompt tuning, latency, token totals (M3, 12:05–12:35)
- [ ] Tune prompts on the team's real voice notes/photos; measure end-to-end latency (text ≤ 4 s, voice/photo ≤ 8 s); make sure the daily summary's tokens-by-provider numbers come from spans; run the full sequence on real WhatsApp with the team.
- **Acceptance:** M3 gate; latency numbers noted in the commit body.
- **Local rehearsal:** Three synthetic trials per input met the first-reply targets on `/sim`. Daily Summary totals matched stored provider spans. The team-recorded media and live channel checks are pending.

### A11 · Freeze support (M4, 12:35–12:50)
- [ ] Bug fixes only; secret scan `git log -p | grep -iE "AIza|gsk_|EAA"` → nothing; brief-sentence grep → nothing; confirm no estimated tokens anywhere.

---

## Ismail: UI + WhatsApp agent integration

### I1 · Frontend shell, channel contract, SSE stub, Meta webhook round trip (M0, 10:00–10:20)
- [ ] **Files:** `frontend/*` (Vite + React + TS + Tailwind + shadcn/ui + TanStack Query), `backend/app/channels/{__init__,base,meta}.py`, `backend/app/events/sse.py` (stub `publish`), `design.md` (read).
- **Do:**
  - Scaffold the frontend; `npm run build` output served by FastAPI (Ubaid's static mount).
  - Contracts from agents.md §4.1 and §4.6.
  - `GET/POST /webhook/meta`: verify token, `X-Hub-Signature-256` on the raw body, parse a text message into an `IncomingMessage`, return 200 immediately, schedule `process_message` (stub) in a background task.
  - Reply to the phone with a plain text via the Graph API (temporary helper; replaced in I4).
- **Acceptance:** the Meta console verifies the webhook through the ngrok dev domain; a message from an allow-listed phone is logged as an `IncomingMessage` and the phone receives an echo; `npm run build` succeeds and `localhost:8000` shows the shell.
- **Refs:** D-006, D-007, NFR-5.

### I2 · `/sim` channel + Chat page + outbound (M1, 10:20–10:50)
- [ ] **Files:** `backend/app/channels/{sim,outbound}.py`, `frontend/src/pages/Chat.tsx` (+ components), `tests/test_channels_sim.py`.
- **Do:**
  - `POST /sim/inbound` (text, audio upload/mic, image upload, button/list taps carrying `interactive_id`) → `IncomingMessage(channel="sim")`.
  - `outbound.send()` dispatching by channel with per-recipient pacing (`OUTBOUND_MIN_INTERVAL_MS`).
  - Sim replies stored in `messages` and pushed via SSE `message_out`.
  - Chat page styled like a plain WhatsApp chat (per `design.md`): phone selector (existing customer / new number / custom), real buttons and lists, PDF links.
- **Acceptance:** typing in `/sim` reaches the orchestrator stub and the echo appears in the chat; a button tap sends the right `interactive_id`; works with Wi-Fi off (localhost).
- **Refs:** NFR-3, D-020.

### I3 · Auth + Board + live SSE (M1, 10:50–11:15)
- [ ] **Files:** `backend/app/owner/{auth,api}.py`, `backend/app/events/sse.py` (real), `frontend/src/pages/{Login,Board}.tsx`, `frontend/src/lib/{api,sse}.ts`, `tests/test_channels_owner_auth.py`.
- **Do:**
  - PIN (bcrypt hash from `.env`) → JWT httpOnly cookie, login rate limit, `require_owner` dependency.
  - `GET /api/owner/board` → `queries.get_board()`.
  - One-tap status buttons → `engine.set_order_status`.
  - SSE `GET /api/events` with an in-process broadcaster; the client invalidates TanStack queries; 5 s polling fallback.
  - Four columns per D-015 (you own D-015: confirm or change it in `decision.md`).
  - Footer with git SHA.
- **Acceptance:** **M1 gate:** the confirmed order appears in the right column within 1 s of the customer's Confirm tap; owner routes return 401 without a login.
- **Refs:** FR-7.1, D-008, D-023, RB-5.

### I4 · Meta adapter complete (M2, 11:15–11:45)
- [ ] **Files:** `backend/app/channels/{meta,outbound}.py`, `tests/test_channels_meta.py`.
- **Do:**
  - Inbound audio/image: media ID → URL → bytes with Bearer, immediately (5-min expiry); host allow-list; size caps.
  - Inbound `interactive.button_reply` / `list_reply` → `interactive_id`.
  - `statuses[]` → `messages.send_status` only.
  - Send text, **reply buttons**, **list messages** (validate limits; fall back to numbered text on error), and **documents** (upload to `/media` → send with filename + caption).
  - Mark read + typing indicator; ~1 s pacing; back off on 131056.
  - Send errors (e.g. 131030 not allow-listed) → SSE `send_failed`.
  - `GRAPH_API_VERSION` from env.
- **Acceptance:** from a real phone a voice note and a photo arrive as `IncomingMessage` with bytes; a 3-button message and a list message display and the taps come back as IDs; a PDF arrives with its filename; replaying a webhook body is dropped by transport dedupe.
- **Refs:** FR-1.2, FR-1.3, FR-8.2, D-020.

### I5 · Decisions page (M2, 11:45–12:05)
- [ ] **Files:** `frontend/src/pages/Decisions.tsx` (+ dialog components), `backend/app/owner/api.py`.
- **Do:**
  - List `queries.list_decisions()`: reason, flag chips, redacted message/transcript, chat transcript, current draft, linked order.
  - **Approve** (one tap), **Correct** (dialog: SKU picker, qty, unit, credit approve, delivery date), **Reject**, **Reply** (free text to the customer, labelled as from the owner, audited) → engine owner actions.
  - Live via SSE `decision_created`.
- **Acceptance:** the new-number credit decision → Approve → the customer gets the result message; a correction on a match → the same message later needs no question (with U9); the complaint card shows the linked order.
- **Refs:** FR-6.4, FR-6.5, FR-7.4–7.6, RB-5 (8 marks).

### I6 · Order detail + v2 diff view + downloads (M2, 11:45–12:05)
- [ ] **Files:** `frontend/src/pages/OrderDetail.tsx`, `frontend/src/components/DiffTable.tsx`.
- **Do:** versions timeline; diff (removed red strike, added green, changed `old → new`, total delta); EN/UR PDF download per version; chat log; stock moves + ledger rows for the order; trace link.
- **Acceptance:** the seed scenario shows v1 → v2 with Rs 1,450 → 1,870 (+420) and both PDFs downloadable.
- **Refs:** FR-5.3, RB-3 (5 marks).

### I7 · Stock, low-stock alerts, Daily summary (M2–M3, 12:05–12:20)
- [ ] **Files:** `frontend/src/pages/{Stock,Summary}.tsx`, `frontend/src/components/LowStockBanner.tsx`.
- **Do:**
  - Stock table (status OK/LOW/OUT) + export buttons (A9 endpoints).
  - Low-stock banner + toast on SSE `low_stock`.
  - Daily summary (sales, credit, cash, by status, top items, open decisions, tokens by provider) + one Recharts bar chart + ledger export button.
- **Acceptance:** Olper's shows OUT from the start; a confirmed order updates stock live; ledger/stock downloads work.
- **Refs:** FR-7.2, FR-7.3, FR-8.3, FR-8.4.

### I8 · Trace page, Data page, Health page (M3, 12:05–12:30)
- [ ] **Files:** `frontend/src/pages/{Trace,Data,Health}.tsx`, `backend/app/owner/api.py` (import/reset endpoints calling Ubaid's loader).
- **Do:**
  - Trace list → span waterfall with JSON, flags, tokens, latency, raw usage; JSONL export (A9 API).
  - Data page: upload catalog/stock/prices/customers/history → `import_file`, show the import report; "Reset demo".
  - Health: DB, keys present, Playwright up, last webhook, channel status, git SHA + red DIRTY badge.
- **Acceptance:** judges can follow one message from receive to send in the Trace page; importing a modified catalog changes prices on the next order; the Health page is all green on the demo laptop.
- **Refs:** ENG-4, ENG-1, DQ-4.

### I9 · Real-WhatsApp rehearsal lead + Twilio adapter (M3, 12:20–12:35)
- [ ] **Files:** `backend/app/channels/twilio.py` (optional, cut list), `tests/test_channels_twilio.py`.
- **Do:**
  - Twilio sandbox adapter (signature validator with the exact public URL, Basic-auth media, numbered-text options, public PDF URL), selectable via `CHANNELS`.
  - Run the full JT sequence on real phones with the team: allow-listed phones, spare "new number" SIM, a free slot for a judge.
  - Time the 3-minute demo script (README §8).
- **Acceptance:** M3 gate; switching `CHANNELS=twilio,sim` or `sim` works with a restart only.
- **Refs:** NFR-3, JT-5.

### I10 · UI polish + freeze (M4, 12:35–12:50)
- [ ] Run the `design.md` self-check on every page; fix only visual bugs; `npm ci && npm run build` from a clean checkout; confirm `git status --porcelain` stays empty after the build (dist is gitignored).

---

## Shared registry: template keys (Ubaid's `ReplyPlan.template_key` → Adeel's templates)

Ubaid emits these keys with these `facts`; Adeel renders them. Add new keys here first (append-only), then use them.

| Key | When | Required facts (all numbers in paisa, computed by code) | Options |
|---|---|---|---|
| `greeting_consent` | first contact | shop_name | — |
| `ask_item_choice` | price-differing candidates | item_text, candidates[{name, unit, price}] | one per candidate (≤ 10) |
| `ask_did_you_mean` | fuzzy suggestion | item_text, suggestion{name, price} | yes / no |
| `ask_history_confirm` | "same as last time" / "usual" | lines[{name, qty_display, price}] | Haan, same / Kuch change |
| `ask_substitute` | out of stock | original{name}, substitute{name, type_note, price}, diff | Haan / Nahi |
| `ask_quantity` | qty missing | item_name | — |
| `ask_unit_conflict` | unit conflict | item_name, a{qty_display, price}, b{qty_display, price} | a / b |
| `ask_unit_ambiguous` | ser/paao for liquid/pack word | item_name, unit_text | — |
| `ask_qty_sanity` | QTY_SANITY | item_name, asked{qty_display}, suggested{qty_display} | suggested / asked |
| `ask_exceeds_stock` | EXCEEDS_STOCK | item_name, available{qty_display} | take available / cancel line |
| `ask_low_confidence_line` | LOW_CONFIDENCE / OCR_ILLEGIBLE | raw_span | — |
| `ask_duplicate` | DUPLICATE_SUSPECT | seconds_ago | Haan, dobara / Nahi |
| `ask_credit_limit` | CREDIT_LIMIT_EXCEEDED | total, balance, limit | Cash / Kam karein / Owner se poochein |
| `confirm_summary` | ready to confirm | order_id, version, lines[{name, qty_display, unit_price, line_total, note}], total, balance_before, balance_after, limit, delivery, payment_mode | Confirm Rs X / Edit / Cancel |
| `order_confirmed` | confirmed | order_id, version, total | — (PDF attached) |
| `v2_diff` | edit applied | order_id, version, changed[], removed[], added[], unchanged[], total_before, total_after, delta, balance_after, limit | Theek hai / Undo |
| `edit_blocked_packed` | EDIT_AFTER_PACKED | order_id, requested_change | — |
| `holding_owner` | any owner-routed flag | reason (complaint, dispute, general, credit, human, cap, sentiment, injection) | — |
| `owner_result` | owner approved/rejected/replied | outcome, order_id?, text? | — |
| `cancelled` | order cancelled | order_id | — |
| `price_info` / `balance_info` | queries | item{name, price, available} / balance, limit | — |
| `rate_limited`, `media_rejected`, `voice_unclear`, `photo_unclear`, `sorry_retry` | degradations | — | — |
| `ask_what_change` | customer tapped Edit / "Kuch change" / "Kam karein", or asked for history with none on file | order_id (null if no order), no_history? | — (free text answer) |

Registry notes (U6, Ubaid; all extra facts are optional for templates):
- `ask_item_choice` also carries `unknown` (true = item not stocked, e.g. an unlisted variant); its last option is then `skip` ("Nahi chahiye").
- `ask_substitute` also carries `from_history` (line came from "same as last time"), `line_diff` and `qty_display`.
- `price_info.item` also carries `unit` (sale unit for "Rs X/unit").
- `confirm_summary.lines[]` also carries `name_ur` and `match_method`; `delivery` may be null.
- Option ids are always `q{pending_question_id}:{key}`; send them back unchanged as `interactive_id`.
- `v2_diff` (U8) also carries `delivery_before` / `delivery_after` (ISO dates or null) and `undo` (true when this version undid an edit; then it has no buttons). `changed[]` rows have `name, qty_display, qty_before, line_total, line_total_before`; `removed/added/unchanged[]` rows have `name, qty_display, line_total`. The same diff is stored in `order_versions.diff_json` for the highlighted invoice.

---

## Integration checkpoints (who meets whom)

| When | Who | What to check |
|---|---|---|
| 10:20 (M0) | all | contracts import cleanly; stubs return; app boots; webhook verified |
| ~10:50 | Adeel + Ismail | `/sim` → orchestrator → stub engine → render → sim chat shows reply |
| ~11:05 | Adeel + Ubaid | real `Extraction` → `handle_extraction` → `ReplyPlan` keys match the registry |
| 11:15 (M1) | all | text vertical slice gate |
| ~11:45 | Ismail + Adeel | real phone voice/photo bytes → STT/OCR spans |
| ~12:00 | Ismail + Ubaid | decisions approve/correct round trip; board columns |
| 12:05 (M2) | all | four judging parts on `/sim` |
| 12:35 (M3) | all | real WhatsApp rehearsal + timed demo |

---

## Requests (append here when you need something from another person)

Format: `- [ ] <from> → <to>: what, why (task ID)`. The owner ticks it when done.

- [ ] _(empty)_
- [ ] Ubaid → Adeel: set `TurnContext.raw_text` (customer text or transcript) when calling the engine (D-031), so a typed "haan" can confirm and "haan lekin…" cannot; render the new `ask_what_change` key (U6)
- [ ] Ubaid → Ismail: owner actions (`owner_approve/correct/reject`) return `DomainResult.replies` for the decision's customer; each plan has `facts["customer_id"]` — render and send them to that customer, and `publish()` the events. `owner_correct` takes `{"alias": text, "sku": right_sku, "wrong_sku": optional, "delivery_date": optional ISO, "reply": optional text}`. `set_order_status` refuses illegal moves with flag `ILLEGAL_TRANSITION` (order unchanged). Read models are live: `get_order_detail`, `list_decisions`, `get_stock`, `get_daily_summary` (U9)
- [ ] Ubaid → Adeel: owner actions call `backend.app.safety.audit.record(actor=, action=, entity=, entity_id=, before=, after=, reason=)` when that module exists (hash-chained insert into `audit_log`); please expose that name, or tell me yours (U9)

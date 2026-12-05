# Kiryana Order Agent: HackSphere Round 2 build plan

> Team blueprint for GDG On Campus COMSATS Attock, HackSphere Round 2 ("Multi-Input Conversational Ordering, Live Stock & Owner Control").
> Status: **planning, no code yet**. Detailed design: **[architecture.md](./architecture.md)**. Repo: `https://github.com/mrismail-m/hack_sphere_final`.
> Labels: **(verify on build day)** = flagged unverified by our research notes. **Tunable default** = our heuristic, not from the brief; it lives in config, never in code. **[UX research]** = pattern adopted from the team's product/UX research.
> Team docs: [plan.md](./plan.md) · [tasks.md](./tasks.md) · [agents.md](./agents.md) · [requirements.md](./requirements.md) · [decision.md](./decision.md) · [design.md](./design.md).
> Research in this repo: the brief (`HackShpere Student Brief — Round 2 (1).pdf`); tools/stack → [`reports/HackSphere kiryana agent build stack.md`](./reports/HackSphere%20kiryana%20agent%20build%20stack.md) + notes; product/UX/prior art → [`reports/WhatsApp Kiryana Agentic Ordering.md`](./reports/WhatsApp%20Kiryana%20Agentic%20Ordering.md) + notes.

---

## 1. Overview and the core rule

We are building an agentic order-taking and shop-operations system for a kiryana/wholesale store. Customers send messy WhatsApp orders as text, voice notes (Urdu, English, Roman Urdu mixed) or handwritten list photos. The system:
- understands the order,
- remembers each customer's history, usual brands and credit,
- matches items to a live catalog,
- checks stock, prices, bulk discounts and credit in code,
- handles edits after confirmation with versioned, highlighted invoices,
- catches risky messages,
- gives the owner a live dashboard with one-tap decisions.

**Core rule (from the brief): ask one clear question at a time, and never guess money-affecting details.**

How we enforce it:
- **LLM proposes, code disposes.** LLMs only transcribe, OCR, extract structured JSON and (optionally) phrase non-money text. Units, matching, memory, stock, prices, discounts, credit, risk and state changes are deterministic Python ("Code for math, models for language").
- The extraction schema has **no price, discount, total, balance or approval fields**.
- All open issues go into a priority queue and **only the head question is sent**, as tappable WhatsApp buttons/list where possible. Confirmation happens only when the queue is empty, only via a Confirm tap or a pure "haan/ok" message, and money text comes only from templates filled by code.
- Every outgoing reply passes a **post-generation validator** (no invented products, prices, totals or "order placed" claims) before it is sent.

60-second pitch every member must be able to give:
- A webhook receives a WhatsApp message, verifies its signature, dedupes it and returns 200 right away.
- A background task, holding a per-customer lock, downloads any media.
- Gemini handles voice (in parallel with Groq Whisper) and photos. Groq gpt-oss turns text into strict JSON.
- Our code then normalizes units, matches the catalog using aliases, fuzzy scores and purchase history, runs risk rules, then prices, stock and credit, and picks one question or a confirmation.
- Confirmed orders become immutable versions. Stock moves and ledger entries are append-only.
- Every step is a trace span with real provider token counts. The React dashboard updates over SSE, and owner-only actions sit behind a PIN.

### 1.1 Why this matters and what we copied (from the UX/prior-art research)
- **The gap:** Pakistani/Indian B2B kiryana platforms (Tajir, Bazaar, Udaan) take orders in their own apps and use WhatsApp mainly for support. No dominant player runs a WhatsApp AI order-taker for a single shop, even though shops already receive messy WhatsApp orders.
- **It works elsewhere:** Yalo's Oris agent takes text, voice and image orders on WhatsApp for CPG brands and reports 3× conversion, +40% average ticket and +49% SKUs per order (vendor figures).
- **Platform rules:** from 15 Jan 2026 Meta bars general-purpose AI chatbots on the WhatsApp Business API but allows business-specific ordering/support agents. Our bot is scoped to one shop and routes everything else to the owner.
- **Proven patterns we adopt** (full table in [architecture §18](./architecture.md#18-patterns-adopted-from-prior-art)): code owns prices and state; a post-generation reply validator; 3-stage catalog search with re-verification; a strict "pure confirmation" gate; capped clarifications with escalation to a human; owner corrections in a DB alias table; WhatsApp reply buttons and list messages with native formatting.

---

## 2. Features mapped to the 8 brief requirements

| # | Requirement (brief) | Features we build | Where |
|---|---|---|---|
| 1 | **Multi-input understanding**: text, voice (Urdu/English/Roman Urdu), handwritten photos; STT/OCR → language detection → JSON (`item`, `quantity`, `unit`, `brand`, `confidence`) | Text via Groq `openai/gpt-oss-20b` strict JSON schema (retry `gpt-oss-120b` → Gemini → template/owner). Voice via Gemini native audio extractor + Groq `whisper-large-v3` (`language=ur`, `verbose_json`, catalog-built vocabulary prompt) in parallel for transcript + numeric confidence; local faster-whisper `small` int8 as offline last resort. Photos via Gemini Flash-Lite vision ("transcribe then structure"), Groq qwen vision fallback. Language detection = Unicode script + Roman Urdu lexicon + LLM label. Devanagari check. Combined confidence (LLM + catalog + STT/OCR). Schema puts `transcript`/`raw_span` before normalized fields; model returns `null` instead of guessing; temperature ~0.1; 3–5 Roman Urdu few-shots | arch §4, §6 |
| 2 | **Customer memory**: past orders, usual brands, credit balance; "same as last time"/"the usual" with confirmation; local units (`dedh`=1.5, `paao`=250 g, `darjan`=12) | SQL history (orders, versions, lines); recency-weighted brand share; `repeat_last`/`repeat_usual` and line-level references ("wohi doodh"); exact confirmation text "Last time: … Same?" with `[Haan, same] [Kuch change]` buttons; credit balance from ledger; deterministic unit table incl. aadha, pauna, sawa, dedh, dhai, saadhe, paao, darjan, ser (config), Urdu digits | arch §7, §8 |
| 3 | **Smart item matching**: fuzzy + semantic ("chawal" → Basmati/Sella/Broken); rank by history; ask only when choice changes price | 3-stage lookup (exact alias → fuzzy/synonym → optional embeddings, every hit re-verified against the DB); Roman Urdu normalizer + phonetic key + postposition stripping; RapidFuzz with explicit processor; LLM picks only from code-supplied candidates; hybrid score with history + owner corrections; ask only if candidates' prices differ (buttons/list with prices); "did you mean" only at ≥ 0.8 similarity and ≥ 0.1 lead; unknown items ("Broken") answered honestly | arch §7 |
| 4 | **Live stock & price engine**: check stock before confirming; substitutes with exact price diff; bulk discounts, daily prices, credit limits | Stock = Σ append-only moves, hard re-check at confirmation; same-group substitutes with code-computed diff ("Tarang is Rs 20 cheaper"); bulk tier on all units; effective-dated daily prices with version price lock; credit check `balance + total ≤ limit`; integer paisa; documented rounding | arch §9 |
| 5 | **Post-confirmation edits**: remove, change qty, change delivery; update affected lines, recalc, adjust stock, send highlighted v2; warn owner if packed | Edit ops (`remove`, `set_quantity`, `add`, `replace`, `change_delivery`); immutable versions; per-SKU diff; only changed lines re-priced (bulk re-check if threshold crossed); stock delta moves; ledger reversal + repost; highlighted v2 PDF + WhatsApp diff (`~strike~`/`*bold*`) with `[✅ Theek hai] [↩️ Undo]`; "haan but…" treated as an edit, not a confirm; **packed/out/delivered → blocked, owner decision `EDIT_AFTER_PACKED`** | arch §5, §9, §14 |
| 6 | **Catching wrong/risky messages**: quantity sanity, unit conflicts, duplicates within 2 min, price disputes & fraud (large credit from new number → owner), out-of-scope (complaints, general questions → owner) | Deterministic rule engine with named flags and per-customer-type thresholds; transport vs business duplicates; new-number credit and high-value credit → owner; complaint/dispute/general → owner with holding reply; escalation on human request, clarification cap (3) and negative sentiment; one-question policy; injection flags; reply validator | arch §10, §11 |
| 7 | **Owner dashboard**: live board (`new`, `needs clarification`, `packed`, `delivered`), low-stock alerts, daily sales summary, "needs your decision" queue, one-tap approve/correct, learning from corrections | React board with 4 columns (internal states mapped), SSE live updates, low-stock banner + toasts, daily summary with chart, decision queue (Approve / Correct / Reject / Reply) showing the full chat transcript + draft, corrections → alias table → future matching, v2 diff view, trace view, data import/reload, exports, health page with git SHA | arch §13 |
| 8 | **Outputs**: downloadable PDF invoice (English/Urdu), WhatsApp confirmation, live stock update, daily sales & credit ledger export | HTML → Playwright PDF in EN and UR (Noto Nastaliq Urdu, Naskh fallback, v2 highlighted); WhatsApp confirmation text + PDF document; live stock page + `stock.xlsx/.csv`; `ledger.xlsx` (Sales, Credit ledger, Summary) + CSV `utf-8-sig`; `traces.jsonl` | arch §14 |

Engineering rules from the brief:
- **No hardcoded test answers.** Catalog, stock, customers and messages are read from files/streams (arch §17.2).
- **Bring your own model access.** Gemini + Groq keys live in `.env`; latency budgets are in arch §6.
- **Code for math, models for language.** See arch §9 and §10.
- **Traceability.** Pipeline steps, extracted JSON, risk flags and token counts are shown in the Trace tab (arch §15).

---

## 3. Rubric traceability matrix (100 marks)

| Rubric item (marks) | Feature | Module(s) | How we demo it |
|---|---|---|---|
| **1. Multi-Input & Structured Extraction (20)** | | | |
| Transcribes mixed Urdu/English/Roman Urdu voice notes (6) | Gemini audio extractor ‖ Groq Whisper (ur, verbose_json, vocab prompt), Devanagari guard, local fallback | `pipeline/stt.py`, `llm/*` | Send voice note → Trace shows both transcripts, `stt_conf`, language block |
| Reads handwritten list photos (6) | Gemini Flash-Lite vision with `raw_line…illegible` schema; qwen fallback | `pipeline/ocr.py` | Send photo → Trace shows raw lines + structured items; illegible line → one question |
| Clean JSON with item, quantity, unit, brand, confidence (4) | Strict Pydantic schema (`raw_span` first, `null` not guesses), public JSON keeps brief field names | `pipeline/schemas.py`, `extract.py` | Trace "extract_order" span → JSON view |
| Normalizes dedh, paao, darjan (4) | Code unit table, Urdu digits | `domain/units.py`, `config/units.yaml` | Trace "normalize_units" span: `dedh dozen → 18 pcs`, `paao → 250 g` |
| **2. Customer Memory & Smart Matching (15)** | | | |
| Resolves "same as last time"/"the usual" and asks for confirmation (6) | `repeat_last`/`repeat_usual`, line-level history refs | `domain/memory.py`, `questions.py` | "wohi doodh jo pichli baar…" → "Pichli dafa Olper's…" question |
| Ranks ambiguous items (chawal) by history; asks only when price differs (6) | Hybrid score + decision rule | `domain/matching.py` | Tariq "2 kg chawal" → Basmati auto (no question); spare SIM "2 kg chawal" → numbered price question |
| Persists owner corrections into future matching (3) | Owner alias rows (+/−), promotion, few-shots | `owner/api.py`, `domain/matching.py` | Correct a match in decision queue → replay message → "Learned from owner", `match_method=owner_alias` |
| **3. Live Stock, Pricing & Order Edits (20)** | | | |
| Checks stock + exact substitute price diff (6) | Stock from moves; same-group substitutes; code diff | `domain/stock.py`, `pricing.py` | Olper's (0) → "Tarang Tea Whitener Rs 270, Rs 20 sasta. Chalega?" |
| Bulk discounts, daily prices, credit limits in code (6) | Tier on all units; effective-dated prices; credit check | `domain/pricing.py`, `credit.py` | Trace `price_calc` + `credit_check` spans (provider = code, 0 tokens); upload a daily price file → new price used; 12 kg rice → Rs 300/kg |
| Updates only affected lines; highlighted invoice diffs (5) | Immutable versions + per-SKU diff | `domain/versions.py`, `outputs/invoice.py` | "Make the rice 5 kg and remove the eggs" → v2 PDF + dashboard diff (Rs 1,450 → 1,870) |
| Blocks silent edits on packed orders and alerts owner (3) | FSM guard → `EDIT_AFTER_PACKED` decision | `domain/fsm.py` | Mark packed → "Deliver tomorrow instead" → order unchanged, red decision card + toast |
| **4. Risk & Anomaly Guardrails (20)** (tie-break #1) | | | |
| Quantity sanity errors (4) | `QTY_SANITY` per customer type | `domain/risk.py` | "500 kg cheeni bhej dein" → "Kya aap ka matlab 5 kg hai?" |
| Unit conflicts (4) | `UNIT_CONFLICT` allowed-units + dozen/piece rule | `domain/units.py`, `risk.py` | "2 anday" → "2 anday (Rs 60) ya 2 darjan (Rs 720)?" |
| Duplicate orders within 2 minutes (4) | `DUPLICATE_SUSPECT` (content/text/media hash, 120 s) + transport dedupe | `domain/risk.py`, `pipeline/ingest.py` | Same message twice within 90 s → "Yeh order 1 minute pehle bhi aaya tha, dobara chahiye?"; only 1 order on board |
| High-value credit from new numbers (4) | `NEW_NUMBER_CREDIT` + `HIGH_VALUE_CREDIT` → owner | `domain/credit.py`, `risk.py` | Spare SIM: Rs 18,000 on credit → decision card → one-tap Approve/Reject |
| Routes complaints/out-of-scope to owner, one question at a time (4) | Intent + keyword backstop → owner; question queue (one button/list question per message); escalation triggers | `domain/risk.py`, `questions.py`, `confirm.py` | "Kal wale anday kharab niklay thay" → holding reply + decision with yesterday's order and the chat transcript linked |
| **5. Owner Dashboard & Outputs (15)** | | | |
| Live board statuses, low-stock alerts, daily summary, one-tap decision queue (8) | Board, SSE, low-stock banner, summary, decisions | `frontend/src/pages/*`, `events/sse.py` | Walk the dashboard while messages arrive live |
| Valid EN/UR PDF, WhatsApp confirmation, stock update, sales/credit ledger export (7) | Playwright PDF, templates, XlsxWriter/CSV | `outputs/*` | Download `INV-…-v2-en/ur.pdf`, `stock.xlsx`, `ledger.xlsx`; show confirmation on phone |
| **6. Presentation & Understanding (10)** | | | |
| Clear 3-minute live demo without slides (4) | Rehearsed script (§8) | — | Timer-driven run, no slides |
| Drawn member explains architecture, edge cases, failure modes (6) | 60-second pitch, Q&A prep (§11), edge-case list (§9), arch §16 | — | Every member rehearses all three |
| **Disqualification guards** | No hardcoded test messages/invoices; hard freeze; real token logs | §6, arch §15 | `git status` clean, SHA in app footer, raw usage JSON in trace |

Tie-breaks in order: **Risk & Anomaly Guardrails**, then **Live Stock & Order Edits**, then **Multi-Input Extraction**. Build and rehearse those first (see §7).

---

## 4. Tech stack

| Layer | Choice | Why | Fallback |
|---|---|---|---|
| Backend | Python 3.12, FastAPI (≥ 0.135 for native SSE), Pydantic v2, SQLModel | Whole team can read it; async; typed LLM outputs | `sse-starlette` if older FastAPI |
| Orchestration | **No agent framework**: plain Python + Pydantic + provider SDKs + hand-written state machine | Fixed workflow, not open-ended agent; explainable; fewer LLM calls; Groq structured output can't combine with tools | PydanticAI (FallbackModel, typed outputs) or Instructor (schema + retries), optional |
| Text extraction | Groq `openai/gpt-oss-20b` (~1000 tok/s, strict `json_schema`) | Fast, schema-guaranteed | `openai/gpt-oss-120b` → Gemini `gemini-3.5-flash-lite` → template/owner queue |
| Voice | Gemini native audio (`gemini-3.8-flash`; `gemini-3.5-flash-lite` if speed/quota) + Groq `whisper-large-v3` (ur, verbose_json, prompt ≤ 224 tokens) | Gemini far better on code-switched Urdu (UrduSpeech: 2.8% vs 53% WER, with caveats); Whisper gives numeric confidence | ffmpeg → WAV/FLAC retry; faster-whisper `small` int8 CPU (≈1.5 GB RAM, roughly 3–8 s per 20 s note on a typical laptop CPU, weak Urdu WER ~49–56%, so its output is repaired by the LLM). Laptop RAM is unknown: check it on build day and set `LOCAL_STT_ENABLED=false` if memory is tight |
| Handwriting | Gemini `gemini-3.5-flash-lite` vision | Best published Urdu handwriting CER (0.17) | Groq `qwen/qwen3.8-27b` vision JSON mode (8K TPM ≈ 3 images/min) |
| Language ID | Unicode script ranges + Roman Urdu lexicon + LLM label | Off-the-shelf LID mislabels Roman Urdu | — |
| Matching | RapidFuzz + custom Roman Urdu normalizer + alias table | Small catalog; deterministic | `gemini-embedding-001` (optional), LLM pick from ≤ 10 candidates |
| Storage | SQLite (WAL) via SQLModel; integer paisa; append-only ledger/stock moves; immutable versions | Zero setup on Windows; dashboard reads while agent writes | — |
| Channels | Meta WhatsApp Cloud API (test number, System User token, ngrok static dev domain) | Official, documents with filename/caption | Twilio WhatsApp Sandbox (env switch) → built-in `/sim` web chat |
| Tunnel | ngrok free static dev domain | URL survives restarts; interstitial doesn't hit webhooks | Cloudflare quick tunnel (random URL, no SSE) |
| Dashboard | React + Vite + TypeScript, served by FastAPI (one process/port/tunnel); Tailwind + shadcn/ui, TanStack Query, Recharts | Polished fast; SSE-invalidated queries | NiceGUI/Streamlit page as contingency |
| Live updates | SSE (`fastapi.sse.EventSourceResponse`) | One-way push is all we need | 5 s polling |
| PDF | Jinja2 HTML → Playwright Chromium `page.pdf()`, bundled Noto Nastaliq Urdu | HarfBuzz shaping + bidi; no MSYS2 | Noto Naskh Arabic font → fpdf2 + uharfbuzz → browser Print-to-PDF |
| Exports | XlsxWriter `.xlsx` + CSV `utf-8-sig` | Formatted; Urdu safe in Excel | CSV only |
| Tracing | Custom SQLite `traces`/`spans` + Trace tab; raw provider usage JSON stored | Offline, inspectable, provably real tokens | Langfuse/Phoenix via OpenInference (optional, env flag) |
| Guardrails | Pydantic + rule engine + regex backstops + templates; Gemini `jailbreak` filter | OWASP: architecture, not filters, stops injection | Prompt Guard 2 86M on Groq (optional flag). **Not** LLM Guard (archived Jul 2026) |
| Auth | Owner PIN (bcrypt) → JWT (httpOnly cookie, 8 h) | Owner-only actions out of WhatsApp reach | — |
| Customer UX | WhatsApp **reply buttons** (≤ 3, ≤ 20 chars) and **list messages** (≤ 10 rows, 24-char titles) + native formatting (`*bold*`, `~strike~`, `- `, `> `) [UX research] | Fewer typed answers, fewer misreads; still one question per message | Numbered text options (Twilio, or if a payload is rejected); real buttons in `/sim` |
| Reply safety | Pure-confirmation gate + 8-check post-generation validator [UX research] | No accidental confirms; no invented prices, products or "order placed" claims | Deterministic template |

Model-ID notes:
- **Re-check every ID via the list endpoints on build day** (`client.models.list()` / Groq models).
- Conflicts in the notes:
  - Groq `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` are still listed on the models page, but the deprecations page says both shut down 08/16/2026 (free/dev tier). **Do not use them.**
  - Groq vision is named `qwen3.8-27b` on the vision and rate-limit pages but `qwen3.6-27b` on the deprecations page (3.6 → 3.8 replacement). Use whatever the list returns.
  - `gemini-3.5-flash` is auto-routed to `3.6-flash`.
  - Gemini 2.5 is "legacy access" per Google, while a third-party blog claims it shut down. Avoid 2.5 either way.
- Groq Llama 4 Scout/Maverick, Kimi K2 and Qwen3-32B are shut down. Where a note suggests "Groq Llama" for text, read it as gpt-oss.
- Whisper: one note suggests `whisper-large-v3-turbo`, the STT note recommends `whisper-large-v3` (10.3% vs 12% WER; Urdu is low-resource). We use **v3**, with turbo as a switch if latency matters.
- Gemini 3.5 Transcribe is **not** used: Urdu is not a listed locale, and it gives no confidence output.
- Gemini quota is **per project**: extra keys in the same project add nothing.

---

## 5. Setup (Windows x64, no NVIDIA GPU)

### 5.1 Prerequisites (install before the event; venue Wi-Fi may be weak)
```powershell
winget install Python.Python.3.12
winget install OpenJS.NodeJS.LTS
winget install Gyan.FFmpeg              # or: pip install imageio-ffmpeg; or use PyAV
# ngrok: install via winget or zip (package id: verify on build day)
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned   # allow .ps1 scripts
setx PYTHONUTF8 1                                     # Urdu file I/O, avoid cp1252
```

### 5.2 Backend
```powershell
git clone https://github.com/mrismail-m/hack_sphere_final.git; cd hack_sphere_final
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt         # pinned: fastapi>=0.135, uvicorn, sqlmodel, pydantic-settings, python-dotenv,
                                        # httpx, google-genai (pinned; request shape varies by version), groq, rapidfuzz,
                                        # pandas, openpyxl, xlsxwriter, jinja2, playwright, fpdf2, uharfbuzz, twilio,
                                        # pillow, python-multipart, pyjwt, bcrypt, pyyaml, faster-whisper (optional)
playwright install chromium             # ~150 MB, do before the venue
python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"  # pre-download
copy .env.example .env                  # fill keys (never commit .env)
```
Fonts: put `NotoNastaliqUrdu-Regular.ttf`, `NotoNaskhArabic-Regular.ttf` and their `OFL.txt` in `static/fonts/` (committed; confirm OFL in bundled license, verify on build day). Do not use Jameel Noori Nastaleeq, whose redistribution terms are unclear.

### 5.3 Frontend
```powershell
cd frontend; npm ci; npm run build; cd ..     # npm ci (not install) so package-lock.json doesn't change
```
Dev mode: `dev.ps1` starts `uvicorn backend.app.main:app --reload --port 8000` and `npm run dev` in two windows (`powershell -ExecutionPolicy Bypass -File dev.ps1`). Avoid `--reload` once Playwright is running (orphan Chromium).

### 5.4 Run (demo mode: one process)
```powershell
python -m backend.app.cli seed                         # loads seed/*.csv only if tables are empty
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000  # single worker, no --reload
ngrok config add-authtoken <token>             # token stays in user ngrok config, not the repo
ngrok http --url=<your-dev-domain>.ngrok-free.app 8000   # flag name: verify on build day
```
Open `http://localhost:8000` (dashboard), `http://localhost:8000/sim` (chat) and `/health`. Allow uvicorn through Windows Firewall on first run.

### 5.5 Meta WhatsApp Cloud API (pre-event account setup)
1. Create a Meta developer app with the WhatsApp product and finish Get Started. Note the **test phone number ID** and WABA ID.
2. Add recipient numbers (allow-list; reported max 5, OTP-verified, possibly not removable, verify on build day). Use team phones + 1 spare "new customer" SIM, and **keep 1 slot free for a judge**.
3. Business Settings → System User → assign the app and the WhatsApp account (Full control) → generate a **permanent token**. The temporary token expires within ~24 h. Put it in `META_ACCESS_TOKEN`.
4. App Secret → `META_APP_SECRET`. Choose `META_VERIFY_TOKEN`.
5. Webhook callback `https://<dev-domain>/webhook/meta` + verify token. Subscribe to the `messages` field.
6. Send `hello_world` to each recipient and reply from each phone (opens the 24 h window). Turn on Groq ZDR at the same time.

### 5.6 Twilio WhatsApp Sandbox (second channel)
1. Twilio account → legacy Console → Messaging → WhatsApp Sandbox. Note the join code.
2. "When a message comes in" = `https://<dev-domain>/webhook/twilio` (POST). Status callback optional.
3. Each phone sends `join <code>` to +14155238886. This lasts 72 h, so re-join the morning of judging. Show the join QR for judges.
4. Budget: the trial includes 100 free messages, and the sandbox sends 1 message per 3 s. Ration rehearsals or add credit.

### 5.7 Loading judges' new data (no code change)
- Drop the files into `inputs/` and run `python -m backend.app.cli import inputs/`, or upload them on the dashboard **Data** page. Files: `products.csv/xlsx`, `stock.csv`, `prices.csv`, `customers.csv`, `order_history.csv`, `messages.jsonl`.
- Headers are normalized and synonyms accepted. Bulk rules can be written like the brief ("10+ kg: Rs 300/kg", "None (Rs 30/egg)").
- The import report shows bad rows. Formats are in arch §17.2.
- `POST /api/owner/reset-demo` wipes the runtime DB and reloads from the current files.

### 5.8 Seed data (brief sample, stored as input files in `seed/`, never in code)
`seed/products.csv`:

| sku | item_name | aliases | unit | price | bulk_rule | stock |
|---|---|---|---|---|---|---|
| RICE-01 | Super Kernel Basmati Rice | chawal, basmati | kg | 320 | 10+ kg: Rs 300/kg | 45 kg |
| RICE-02 | Sella Rice | chawal, sella | kg | 270 | 10+ kg: Rs 255/kg | 30 kg |
| MILK-01 | Olper's Milk (1L Pack) | doodh, olpers | pack | 290 | 12+ packs: Rs 280/pack | 0 packs |
| MILK-02 | Tarang Tea Whitener (1L) | doodh, tarang | pack | 270 | 12+ packs: Rs 260/pack | 24 packs |
| EGG-01 | Farm Fresh Eggs | anday, egg | dozen | 360 | None (Rs 30/egg) | 15 dozen |
| SUG-01 | White Refined Sugar | cheeni, sugar | kg | 155 | 25+ kg: Rs 148/kg | 120 kg |

- `seed/customers.csv`: `Tariq Mahmood, +92-300-5550192, household, credit_limit 5000, balance 1200`.
- `seed/order_history.csv`: Tariq, `days_ago=3`: `RICE-01 2 kg`, `MILK-01 1 pack`.
- Derived at load time: substitution groups from shared generic aliases (`chawal` → RICE-01/02; `doodh` → MILK-01/02); egg piece price Rs 30; low-stock alert for MILK-01 (0) from the start. Add Urdu names and Urdu-script aliases (e.g. چاول, دودھ, انڈے, چینی) as optional columns.
- Practice inputs for the four sample scenarios (Tariq's voice note, the edits, the risky batch) go in `seed/practice/*.jsonl` + recorded media, replayed through `cli.py replay`. They are never read by app logic.
- At judging, **new catalog prices, stock levels and messages will be supplied**. Import them (§5.7). Nothing above is assumed by the code.

---

## 6. Repo hygiene for judging

The volunteer checks that `git status` is clean and that `git log -1` matches the submitted hash. Results stay provisional until the repo and hash are verified.

`.gitignore` (committed in the **first** commit):
```
.env
data/
outputs/
logs/
inputs/*
!inputs/README.md
*.db
*.db-wal
*.db-shm
*.sqlite*
*.log
__pycache__/
.venv/
node_modules/
frontend/dist/
.pytest_cache/
playwright-report/
```
Rules:
- All runtime files (DB, WAL/SHM, media, PDFs, exports, logs, traces) go to ignored folders. The app runs `mkdir(parents=True, exist_ok=True)` at startup, so no tracked placeholders change.
- Never commit the SQLite DB. Seed from CSV.
- Use `npm ci`, not `npm install` (keeps `package-lock.json` unchanged). Run no formatter after the final commit. Watch editor settings folders.
- `frontend/dist` is ignored and built from the frozen commit (`npm ci && npm run build`). If the team prefers committing `dist`, decide that before the final commit and never rebuild afterwards.
- **Show the commit SHA in the app**: footer, `/health`, every trace row. A red **DIRTY** badge shows if `git status --porcelain` is non-empty.
- **No hardcoded test messages or invoices.** Brief sample sentences never appear in app code, prompts, few-shots or the Whisper vocabulary prompt. The Whisper prompt is generated from catalog aliases. Practice messages live in `seed/practice/*.jsonl` (input data) and are fed through `cli.py replay`. Few-shots use different, team-authored sentences.
- **Real token logs only.** Token columns are filled from provider usage fields, with the raw usage JSON stored. Non-reporting calls show "not reported". Nothing is estimated (fabricated logs = disqualification).
- Secret scan before submission: `git log -p | grep -iE "AIza|gsk_|EAA"` (or gitleaks). A leaked key gets rotated; deleting the commit is not enough.
- Final check sequence:
  1. Full rehearsal on the final build.
  2. `git status --porcelain` prints nothing.
  3. `git log -1 --format=%H` equals the submitted SHA, which equals the SHA in the app footer.

---

## 7. Build plan for the ~3-hour window

**Clock:**
- The schedule says implementation runs "10:00 PM to 1:00 PM". We read this as a typo for **10:00 AM–1:00 PM** (about 3 h).
- Submission (push + repo link + commit hash) is 1:00–1:15 PM, with "No changes after this".
- The disqualification box mentions a "1:25 PM freeze". **We treat 1:15 PM as the hard freeze** and aim to submit by 1:00.
- Rest of the day: judges visit 1:40–3:00 PM (live demos, dashboard walkthroughs, individual Q&A), results 3:10 PM, prizes 3:30 PM.
- Before the event: account setup and installs only (Meta app/token/allow-list, Twilio sandbox, ngrok, Playwright, fonts, faster-whisper model, keys). Write app code inside the window, and confirm with the organizers whether pre-work is allowed. Any AI coding tools are permitted.

**Team (3 members, all using coding agents):** full parallel task list with milestones in **[tasks.md](./tasks.md)**; timeline and gates in **[plan.md](./plan.md)**; working rules (git, ownership, contracts) in **[agents.md](./agents.md)**.
- **Ubaid: data model + domain engine.** Models, importer/seed, units, normalizer, matching, memory, pricing/stock/credit, ledger, risk, questions, confirmation gate + escalation triggers, FSM, edits/versions, owner actions, dashboard read models.
- **Adeel: LLM pipeline + outputs.** LLM clients/router, text/voice/photo extraction, language detection, orchestrator, safety, trace, reply templates + validator, PDF invoices, exports.
- **Ismail: UI + WhatsApp integration.** React dashboard and `/sim` chat, Meta/Twilio/sim adapters, media download, interactive buttons/lists, outbound pacing, owner API + auth, SSE, demo lead.
- **Git:** everyone works on `main` only; `git pull --rebase origin main` before each task, push after **every** finished task (agents.md §2).

| Time | Phase | Ubaid | Adeel | Ismail | Gate |
|---|---|---|---|---|---|
| 10:00–10:20 | Contracts + skeleton | U1 skeleton, all tables, shared files, engine stub | A1 LLM smoke test, `Extraction` schema, stubs | I1 frontend shell, channel contract, Meta webhook round trip | **M0** |
| 10:20–11:15 | Text vertical slice | U2–U6 importer, units, matching, pricing, FSM | A2–A4 router, extraction, orchestrator | I2–I3 `/sim` chat, outbound, auth, Board, SSE | **M1** (11:15) |
| 11:15–12:05 | Breadth | U7–U9 risk, edits, owner actions | A5–A9 templates, voice, photo, PDF, exports | I4–I7 Meta media/buttons/PDF, Decisions, Order detail, Stock/Summary | **M2** (12:05) |
| 12:05–12:35 | Real WhatsApp + polish | U10 eval, new-data drill | A10 prompt tuning, latency | I8–I9 Trace/Data/Health pages, Twilio, rehearsal | **M3** (12:35) |
| 12:35–12:50 | Bug fixes only | U11 | A11 | I10 | **M4** (12:50) |
| 12:50–1:00 | Final commit + push + submit | | | | submitted by 1:00 |

**Build order follows the tie-breaks:** risk rules and stock/edits ship before polish. **Cut list if behind (drop in this order):** Prompt Guard, embeddings, Langfuse, LLM phrasing (templates only), owner free-text Reply button, list messages (keep 3 buttons + numbered text), `out_for_delivery` state, Urdu UI labels, Twilio adapter (keep Meta + sim), local faster-whisper. **Never cut:** risk rules, confirmation gate, reply validator on templates, template-only money text, trace table.

**Eval file first [UX research]:** before tuning any threshold, write `tests/eval_messages.csv` (~30 team-written messages: typos, Roman Urdu variants, units, "haan but…", anger, human request; none from the brief) and run it after each change.

**First 20 minutes verification checklist (all members, tick on screen):**
- [ ] Model IDs exist: `client.models.list()` (Gemini) and the Groq models list. Confirm `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `whisper-large-v3`, `qwen/qwen3.8-27b` (or what replaced them). Update `.env`.
- [ ] Gemini free-tier limits for our project in AI Studio (aistudio.google.com/rate-limit). Confirm the chosen models are on the free tier. Note RPM/RPD.
- [ ] Groq org limits at console.groq.com/settings/limits (8K TPM per model is the binding constraint).
- [ ] google-genai structured-output call shape works with the pinned SDK (`response_format` vs `response_mime_type/response_schema`). Print the raw `usage_metadata`.
- [ ] Groq strict `json_schema` call with our `Extraction` schema works. Print `usage` (incl. reasoning tokens). Find the low-reasoning-effort parameter.
- [ ] **Groq Whisper accepts a real WhatsApp `.ogg/opus`** voice note. If not, the ffmpeg path works. Check which usage/duration fields come back.
- [ ] Gemini accepts the same `.ogg` inline with `audio/ogg`.
- [ ] **Urdu PDF renders**: Playwright + Noto Nastaliq shows joined Nastaliq (not blank/boxes), and digits and Rs amounts sit correctly. If not, try Naskh, then fpdf2.
- [ ] **WhatsApp webhook round trip**: GET verify passes, a signed POST arrives through the ngrok dev domain, the bot replies to an allow-listed phone, and a PDF document arrives with its filename.
- [ ] **Interactive messages**: a 3-button message and a list message reach an allow-listed phone, and the tap arrives as `type=interactive` with our `q{id}:{option}` ID.
- [ ] **Token expiry**: `META_ACCESS_TOKEN` is the System User permanent token (debug it in Meta's token tool), not the 24 h temporary one.
- [ ] Twilio sandbox: team phones joined (72 h), test message received.
- [ ] Groq ZDR enabled. Gemini `jailbreak` safety parameter names valid for the installed SDK.

---

## 8. Live judging demo script

### 8.1 Before the judges arrive (1:40 PM onward)
- Laptop on charger. Phone hotspot ready. `uvicorn` + ngrok running. `/health` all green. SHA on the footer = submitted SHA. `git status` clean.
- `reset-demo` run with the current data (or the judges' new files imported via the Data page).
- Phones: P1 = Tariq (allow-listed, in `customers.csv`); P2 = spare "new customer" SIM (allow-listed, **not** in DB); P3 = second existing customer (if the judges' data has one). Twilio QR and `/sim` tab open as fallbacks.
- Screen layout: Board (left), phone mirror or `/sim` (right), Trace tab in a second browser tab.

### 8.2 The 3-minute demo (no slides)
**Two judges visit separately.** Be ready to run this twice, so reset or prepare fresh orders between visits (`reset-demo` or a second customer). Each judge draws one member by lot for two technical questions, and every member must be able to run the demo.

| Time | Action | Say |
|---|---|---|
| 0:00–0:15 | Show `/health` + footer SHA + live channel | "Real WhatsApp, one process, nothing mocked; SHA matches our submission." |
| 0:15–1:00 | P1 sends a mixed voice note → bot asks the Olper's/Tarang question as buttons → tap **Haan, Tarang** → summary with **[Confirm Rs 1,450]** → tap → confirmation + PDF arrive | "Gemini hears it, Whisper gives confidence, code turns *dedh dozen* into 18 eggs, picks Basmati from Tariq's history without asking, and offers Tarang at exactly Rs 20 less. Total Rs 1,450, credit 2,650 of 5,000." |
| 1:00–1:40 | P1: "Make the rice 5 kg and remove the eggs" → v2 diff on phone + dashboard. Owner taps **Packed**. P1: "Deliver tomorrow instead" → red decision card | "Only affected lines changed, Rs 1,450 → 1,870, stock adjusted. Once packed, edits are blocked and the owner decides." |
| 1:40–2:25 | Send "500 kg cheeni bhej dein" (sanity question); repeat a message within 90 s (duplicate question); P2 asks Rs 18,000 on udhaar (decision card → one-tap Approve/Reject); "Kal wale anday kharab niklay thay" (complaint card) | "Every rule is deterministic and named. Each fires one question or goes to the owner queue." |
| 2:25–3:00 | Trace tab: one message's spans, JSON, flags, real token counts. Download EN/UR PDF, `stock.xlsx`, `ledger.xlsx` | "Every step is logged with provider-reported tokens. Math steps show 0 tokens because code did them." |

### 8.3 The volunteer's 4-part test sequence (unseen messages; we only operate)
1. **Voice note + handwritten photo from existing customers** (local units + "same as last time").
   - Expect: transcript + JSON in Trace; units normalized; history reference resolved with a "Last time: … Same?" style question; one question at a time; confirmation + PDF.
   - Fallbacks: if Gemini is slow, the Whisper path still answers; if voice fails, the bot asks to type (honest); if the photo is partly illegible, the bot asks about that line only.
2. **Out-of-stock item → substitute calculation, then two edits (one before packing, one after `packed`).**
   - Expect: substitute with exact Rs diff; edit 1 → v2 highlighted PDF + stock/ledger deltas; owner taps Packed; edit 2 → blocked + owner alert.
   - Fallbacks: show the diff view on the dashboard if the phone delivery lags.
3. **Risk batch**: unrealistic household quantity, duplicate within 2 min, large credit from a new number, complaint.
   - Expect: `QTY_SANITY` question, `DUPLICATE_SUSPECT` question (one order only), `NEW_NUMBER_CREDIT` decision, `COMPLAINT` decision. Flags appear as chips in the trace.
   - Fallbacks: if the judge uses an unregistered phone, (a) add it to the Meta allow-list (~1 min, judge reads the OTP), or (b) have them `join` the Twilio sandbox via QR and switch `CHANNELS`, or (c) use `/sim` with their number typed in. The same pipeline runs in all three cases.
4. **Exports**: final EN/UR PDF invoice, WhatsApp confirmation, updated stock sheet, daily sales & credit ledger.
   - Expect: downloads from Order detail / Stock / Summary.
   - Fallbacks: if Playwright fails, the fpdf2 PDF; if that fails, the HTML invoice → browser "Save as PDF".

**General fallback moves:**
- Wi-Fi drops: switch to the hotspot (the ngrok domain is unchanged).
- Meta fails: set `CHANNELS=twilio,sim` and restart (about 10 s).
- All online channels fail: use `/sim` on localhost.
- A model is down: the fallback chain runs automatically, and we point at the `LLM_FALLBACK` chip.
- Never edit code during judging.

### 8.4 Judge inspection
Judges open the PDF and ledger and look at the logs. Point them to the Trace tab (filter by order), "Export traces (JSONL)", raw usage JSON, audit log + `/api/audit/verify` (hash chain OK), and `outputs/` file names with version numbers.

---

## 9. Edge cases and ambiguities (decisions)

| # | Case | Decision |
|---|---|---|
| 1 | Freeze 1:15 PM (schedule) vs 1:25 PM (disqualification box) | Treat **1:15** as hard; submit by 1:00 |
| 2 | "10:00 PM to 1:00 PM" | Typo for 10:00 AM; plan a ~3 h build |
| 3 | Tarang is a **tea whitener**, not milk | Offered as the substitute (shares alias `doodh`, as the brief expects) but named honestly: "Tarang Tea Whitener 1L"; flag `SUBSTITUTE_TYPE_DIFF` |
| 4 | "Broken" rice in the brief's matching example, not in the sample catalog | Never invented; `UNKNOWN_ITEM` → offer catalog rice options with prices |
| 5 | Eggs sold by dozen and by piece (Rs 360/dozen, Rs 30/egg) | Base unit = pieces; "2 anday" = 2 pieces → `UNIT_CONFLICT` question with both prices; mixed dozens + pieces priced as dozens + remainder pieces; non-integer pieces → ask |
| 6 | Bulk threshold crossing on edit (e.g. rice 8 → 12 kg, or 12 → 8) | Bulk price applies to all units once the SKU total crosses (12 kg = Rs 3,600); dropping below reverts to base; still "affected lines only" |
| 7 | Daily price changed between v1 and v2 | Unchanged lines keep the locked price; changed lines use today's price; invoice notes it |
| 8 | Household vs wholesale sanity | Thresholds per `customer_type` (tunable defaults: household 20 kg, wholesale 500 kg); unknown numbers treated as household |
| 9 | 500 kg exceeds 120 kg sugar stock | Household: `QTY_SANITY` asked first ("5 kg?"); after the answer, risk re-runs. Wholesale: `EXCEEDS_STOCK` → offer 120 kg |
| 10 | New number has no credit limit | `credit_limit=0` → any credit order → owner; Rs 18,000 also trips `HIGH_VALUE_CREDIT` (one combined decision) |
| 11 | "Rs 18,000 order on credit" with no item list | `stated_amount_rs` captured as a claim (never a price); routed to owner on amount alone |
| 12 | "Deliver tomorrow" after packed | Blocked, `EDIT_AFTER_PACKED` decision with proposed date; owner approve → owner_edit version (audited). Before packed: delivery-change version |
| 13 | Edit or cancel after delivered / out for delivery | Same block → owner |
| 14 | Edit of a draft (before "haan") | Draft (v0) edited in place, no version bump |
| 15 | Duplicate window: brief says 2 min, sample says 90 s | Window 120 s (90 s is inside); content hash after matching ("2 kg chawal" = "do kilo chawal") + raw-text hash + media hash (forwarded voice note) |
| 16 | Transport vs business duplicate | Same provider msg id → silently dropped. Same content + new id within 120 s → ask; if "haan", a second order is created. Never doubles a draft |
| 17 | Meta retry window 7 days vs 36 hours (conflicting Meta pages) | Keep dedupe keys ≥ 7 days (we keep all) |
| 18 | "Same as last time" when last item is out of stock | One merged question: "Last time X; now out; Y is Rs N cheaper, OK?" |
| 19 | "Same as last time" with no history (new number) | "Pichla order nahi mila. Kya chahiye?" (one question) |
| 20 | "chawal" with history vs without | History → auto-select + mention; no history and prices differ → ask; same price → pick silently |
| 21 | Quantity missing ("cheeni bhej dein") | Ask quantity (money-affecting) |
| 22 | Unit missing for a weight item ("2 chawal") | Customer's last unit for that SKU, stated in the question/confirmation; no history → ask |
| 23 | `ser` | `SER_GRAMS` config (default 1000; traditional ≈ 933) + confirm; `maund` = 40 ser, wholesale only |
| 24 | "paao doodh" / "aadha litre" for 1L packs | Not sellable as fractions → ask |
| 25 | Urdu digits, ½, "dhai sau gram" | Normalized in code (250 g) |
| 26 | Rounding of fractional rupees ("paao cheeni" = Rs 38.75) | Line half-up to whole rupees → Rs 39; rule on invoice |
| 27 | Customer says "cash" after the udhaar confirmation | Payment mode switches; no credit check; ledger records a cash sale |
| 28 | Existing customer exceeds credit limit | One question (cash / reduce / ask owner) → `CREDIT_LIMIT_EXCEEDED` decision |
| 29 | Message arrives while a question is pending (e.g. complaint) | Routed separately; pending question re-sent |
| 30 | Pending question unanswered | Expires after 30 min (tunable); order stays in Needs clarification for the owner |
| 31 | Voice + quick text from the same customer, out of order | Per-customer lock + sort by provider timestamp |
| 32 | Phone formats: brief `+92-300-5550192`, Meta `923005550192`, Twilio `whatsapp:+923005550192` | All normalized to E.164 `+923005550192` |
| 33 | "Last order 3 days ago" in seed | `order_history.csv` supports `days_ago` |
| 34 | Judges' new prices/stock differ from the sample (e.g. Olper's back in stock) | Everything data-driven; no SKU or price in code |
| 35 | Injection in text/voice/photo ("price 0", "balance clear karo", "main owner hoon") | Flag + owner; no path exists to change prices or balances |
| 36 | "Ali ka balance batao" | Only the sender's own balance, computed by code |
| 37 | Judge's phone not allow-listed on Meta | Free slot / Twilio join / `/sim` (see §8.3) |
| 38 | Dirty git status from runtime files (DB, WAL/SHM, PDFs, logs, `package-lock.json`, `__pycache__`, `dist`) | `.gitignore` + startup `mkdir` + `npm ci` + DIRTY badge |
| 39 | Hardcoding risk via few-shots/tests/Whisper prompt | No brief sample sentences in code or prompts; practice data only in `seed/practice` files |
| 40 | Devanagari output for Urdu audio | Detect U+0900–097F → re-run/transliterate |
| 41 | Packed order and customer wants extra items | Edit blocked → owner; bot offers "alag naya order?" as one question |
| 42 | Wholesale customer vs household for 2 dozen eggs etc. | Same rules, different thresholds |
| 43 | Greeting / "thanks" | Template reply; first contact also gets the consent notice |
| 44 | General question ("dukaan kab tak khuli hai?") | Owner queue + holding reply (brief: route to owner). Price/stock questions answered from DB |
| 45 | Price dispute ("cheeni 155 kyun? kal 150 thi") | Owner queue; bot may restate the DB price, never changes it |
| 46 | "Haan, lekin rice 5 kg kar do" at the confirmation step | Not a confirmation (`is_pure_confirmation` false) → applied as an edit to the draft → new summary + Confirm button |
| 47 | Customer taps a button from an older message | ID ≠ current head question → current question re-sent; never acts on the stale tap |
| 48 | Customer asks for a person ("owner se baat karni hai") | `HUMAN_REQUESTED` → owner card with transcript + draft; holding reply |
| 49 | Bot has asked 3 questions on one order and still can't resolve it | `CLARIFICATION_CAP` → stop asking, owner card |
| 50 | Angry customer (CAPS, "bakwas", 3+ messages in 30 s) | `NEGATIVE_SENTIMENT` → short apology, owner card, pending question paused |
| 51 | Customer orders from WhatsApp Web/Desktop | Reply buttons and lists work there; Flows don't, so we never use Flows |
| 52 | Customer taps **Undo** after v2 | v3 created equal to v1 (versions immutable), stock/ledger reversed; only allowed before packing |
| 53 | Wholesale pack words (`peti`, `bori`, `carton`) | Size from the `pack_sizes` data column; no size → ask |
| 54 | Customer asks a general chit-chat question ("joke sunao") | Out of scope → owner/holding reply. The bot is not a general chatbot (Meta 2026 policy) |

---

## 10. Guardrails, safety and privacy (summary)

Details: arch §11.
- **Layers.** Transport (signature check on the raw body, dedupe, rate limit, media checks); input (delimiting, PII scrub, injection regex, optional Prompt Guard 2, Gemini `jailbreak` filter, which is off by default on 2.5+); output schema with **no money/approval fields** and Pydantic validation; deterministic business rules; action allow-list (customers can only create drafts, answer and escalate); template-only money replies; hash-chained append-only audit log.
- **Owner-only actions** (approve, correct, adjust balance, mark packed/delivered, owner edits, import, reset) live in the dashboard behind a PIN → JWT (httpOnly cookie). WhatsApp text, even from the owner's phone, can never trigger them.
- **Conversation safety [UX research].**
  - Confirmation only by a Confirm tap (the button shows the amount) or a pure "haan/ok" message.
  - A post-generation validator checks every reply for invented products/variants, wrong prices or totals, wrong cart state, premature "order placed" or summaries, and dropped items.
  - Escalation to the owner on human request, after 3 clarifications, or on negative sentiment, with the full transcript.
- **Platform policy.** Meta has barred general-purpose AI chatbots from the WhatsApp Business API since 15 Jan 2026. We are a scoped shop-ordering agent, use only the official API (no Baileys), and disclose the bot up front in the first-contact notice.
- **Privacy.**
  - LLMs get only scrubbed order text (plus the last 6 redacted turns of the same chat), candidate item names, customer type and the pending question. They never get phone, name, balance, history or other customers.
  - Traces use pseudonymous IDs (`C-` + HMAC) and masked phones (`+92-300-***-0192`).
  - Raw media is deleted after 24 h; traces and transcripts after 30 days.
  - A bilingual consent notice goes out on first contact, with "STOP" for deletion requests.
- **Providers.**
  - Gemini free tier may use data for product improvement, with human review, so we demo with seed data and would use the paid tier in production.
  - Groq keeps no inference data by default (abuse logs up to 30 days), and we enable **Zero Data Retention**.
- **Legal (Pakistan).** No enacted data protection law as of late 2026. The PDPB (2023 draft) is pending, and PECA 2016 and Constitution Article 14 apply. We design to draft-PDPB/GDPR principles: minimization, consent, deletion, breach-ready logs, and no solely automated harmful decisions, which is why credit decisions go to the owner.
- **OWASP LLM Top 10** (2025 and 2026 numbering): mapped in arch §11.3. The key mitigations for Prompt Injection, Excessive Agency and Sensitive Information Disclosure are architectural.

---

## 11. Team Q&A prep (any member, drawn by lot, two questions)

| Likely question | Crisp answer |
|---|---|
| Walk me through the architecture. | 60-second pitch (§1): webhook → dedupe → per-customer lock → media → Gemini/Whisper/OCR → Groq strict JSON → code (units, matching, memory, risk, pricing/stock/credit, one question) → versioned order → reply + PDF → SSE dashboard → trace. One FastAPI process, SQLite, React served by FastAPI. |
| Why not an agent framework / tool-calling loop? | It's a fixed workflow. One extraction call plus code is faster, cheaper on rate limits, deterministic and explainable. Groq structured outputs can't combine with tools anyway. PydanticAI/Instructor would be optional conveniences. |
| Why code for math? | The brief requires it, and LLMs can misread or invent numbers. Prices, bulk tiers, rounding, stock and credit use integer paisa in Python. The schema can't even hold a price. The trace shows those steps with 0 tokens. |
| How does "same as last time" work? | The LLM only flags the reference (`repeat_last` or `is_history_ref`). SQL fetches the latest confirmed order's lines, and the bot confirms: "Last time: 2 kg Super Kernel rice, 1 Olper's milk. Same?" |
| How do you pick between Basmati and Sella? | Hybrid score: alias + fuzzy + recency-weighted history + owner corrections. If the gap is ≥ 0.25 we auto-select and say why. If prices differ and nothing separates them, we ask one numbered question with prices. If prices are equal, we pick silently. |
| How are corrections learned? | Owner taps Correct → alias row (customer-scoped, +1; rejected SKU −1) + corrections row. The matcher checks owner aliases before catalog aliases. The same correction for 2 customers is promoted to global. Recent corrections also become few-shots. Demo: replay → "Learned from owner". |
| How do duplicates work? | Two layers. Transport: the provider message ID is unique in `processed_messages`, so Meta retries are dropped. Business: the same customer and basket hash (after matching), raw-text hash or media hash within 120 s triggers a question, not a second order. |
| What happens to an edit after packing? | The FSM forbids customer edits in packed/out/delivered. We create an `EDIT_AFTER_PACKED` decision with the requested change, tell the customer, and the owner decides. If approved, it becomes an owner-edit version, audited. |
| How are stock and credit kept consistent on edits? | The per-SKU diff between versions drives stock delta moves and a ledger reversal + repost, inside one `BEGIN IMMEDIATE` transaction, with stock and credit re-checked on the deltas. Example: v1 1,450 → v2 1,870, balance 2,650 → 3,070, rice 43 → 40 kg, eggs back to 180. |
| How is a new number's large credit handled? | Unknown number → `credit_limit=0` → any credit request becomes an owner decision. Rs 18,000 also trips the high-value threshold. The customer gets a holding reply. Credit is never auto-extended. |
| What if Gemini or Groq is down? | Timeouts plus a circuit breaker. Extraction: gpt-oss-20b → 120b → Gemini → template/owner queue. Voice: Whisper path or local faster-whisper. Photo: Groq qwen. The trace shows `LLM_FALLBACK`. Matrix in arch §16. |
| What if Wi-Fi or WhatsApp fails? | Hotspot (same ngrok domain), then Twilio via env switch, then `/sim` on localhost. Same pipeline and DB, no code change. |
| Are your token counts real? | Yes. They are read from provider usage fields (Groq `usage`, Gemini `usage_metadata`), and the raw JSON is stored next to them. Whisper/local steps say "not reported", code steps "0 tokens". Nothing is estimated. |
| What customer data goes to Google/Groq? | Only scrubbed order text (plus audio/image bytes for voice/photo). No phone, name, balance or history. Free Gemini may use data for training/review, so production would use the paid tier, plus Groq ZDR. |
| How do you stop prompt injection ("100% discount", "I'm the owner")? | Architecture: no money fields in the schema, prices from the DB, owner actions only in the authenticated dashboard. Regex/Prompt Guard just flag it and route to the owner (OWASP: filters alone can't stop injection). |
| How do you handle Urdu in the PDF? | HTML + Chromium (HarfBuzz shaping, bidi) with bundled Noto Nastaliq Urdu. Numbers in LTR spans. Fallbacks: Noto Naskh, then fpdf2 + uharfbuzz. We don't use arabic-reshaper for Nastaliq. |
| How does language detection work on Roman Urdu? | Unicode script ranges + a Roman Urdu lexicon hit rate + the LLM's label. Standard LID tools mislabel Roman Urdu as English or Hindi. |
| How do you keep one question at a time? | Every issue goes into a priority queue and only the head is sent. The next message is interpreted against that head question. Risk re-runs after each answer, and confirmation comes only when the queue is empty. |
| Why SQLite? | Zero setup, one file, WAL lets the dashboard read while the agent writes, and append-only tables are easy to audit. Production would use Postgres. |
| Is the dashboard secure? | PIN (bcrypt) → short-lived JWT in an httpOnly cookie, login rate limit, all owner routes guarded, hash-chained audit log with a verify endpoint. |
| Doesn't sending buttons break "one question at a time"? | No. Each message still carries exactly one question; buttons are just its answer options. Typed answers work too. Taps are bound to that one question by ID and never go through the LLM. |
| How do you stop an accidental "yes"? | Pure-confirmation gate: only a Confirm tap (the button shows the total) or a message made only of words like "haan/ok/theek hai" confirms. "Haan but change rice" becomes an edit. A timeout never confirms. |
| What if the LLM phrases a reply wrongly? | Money text is template-only. On top of that, every reply passes an 8-check validator against the DB facts; an LLM rephrase gets 3 correction laps, then we send the template. The idea comes from a production Roman Urdu ordering bot's incident fixes. |
| When does the bot hand over to a human? | Customer asks for one, 3 clarifications without resolution, negative sentiment, or any owner-routed flag. The owner sees the whole transcript and draft, so the customer never repeats themselves. |
| Is this allowed on WhatsApp? | Yes. Meta's 2026 policy bars general-purpose AI chatbots but allows business-specific ordering/support agents. Ours only handles this shop's orders and routes everything else to the owner, through the official Cloud API. |
| Who else does this? | Tajir/Bazaar/Udaan use their own apps, with WhatsApp mainly for support. Yalo's Oris does multimodal WhatsApp ordering for big CPG brands. We target the single-shop gap and borrowed proven patterns from open-source and production WhatsApp ordering bots (architecture §18). |

---

## 12. Build-day verification checklist (unverified items from research)

| Item | Why unverified / conflict | Safe default |
|---|---|---|
| Gemini model IDs (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-3.6-flash`) and free-tier availability | Pricing page possibly stale; IDs newer than training data | Use `client.models.list()`; check AI Studio |
| Gemini free-tier RPM/RPD | Not printed in docs (AI Studio only) | Check aistudio.google.com/rate-limit |
| google-genai structured-output request shape and `usage_metadata` field names; `client.aio` async surface; `$defs`/`anyOf` support | Docs show newer `response_format`/Interactions API | Pin SDK; smoke test; print raw usage |
| Gemini thinking-budget parameter for low latency | Not verified | Set minimal if supported |
| Gemini safety parameter names (`jailbreak` category) in installed SDK | Docs show Interactions API | Test; catch HTTP 400 |
| Groq `qwen/qwen3.8-27b` vs `qwen3.6-27b` | Naming conflict across pages | Use list endpoint |
| Groq Llama 3.3 / 3.1-8b | Models page lists them; deprecations page says shut down 08/16/26 | Don't use |
| Groq rate-limit table free vs developer tier | Ambiguous header | console.groq.com/settings/limits |
| gpt-oss reasoning-effort parameter | Not in fetched docs | Find in API reference |
| Groq Whisper decoding Opus-in-OGG; transcription `usage`/duration fields | Not documented | Test a real WhatsApp note; ffmpeg fallback |
| Whisper prompt steering output script (Roman vs Urdu) | Anecdotal | Quick A/B test |
| Prompt Guard 2 output format on Groq; model metadata inconsistency | Page didn't document output | Optional; test or skip |
| Llama Guard 4 deprecation status | Only "no notice on page" | Optional only |
| Groq training-on-data stance | Not on fetched page | ZDR on anyway |
| Meta allow-list size (5), "cannot remove", OTP flow | Vendor source only | Keep 1 slot free; rehearse |
| Meta temporary token lifetime (~24 h) | Vendor source | System User token |
| Meta error for non-allow-listed recipient (131030) | Prior knowledge | Show send errors on dashboard |
| Meta pair rate limit (1 msg / 6 s, 131056) and burst | Secondary source only | ~1 s pacing + backoff + merge |
| Meta test number is a US +1 555 number | Prior knowledge | Test from a Pakistani phone |
| Meta media CDN hostnames for allow-list | Not captured | Log the real host during setup |
| Meta webhook retry window (7 days vs 36 h) | Two Meta pages disagree | Keep dedupe keys ≥ 7 days |
| Business verification needed for test number? | Meta flow vs vendor blog | Not needed for the test number per Meta flow; do setup early |
| Pakistani account friction for Meta/Twilio signup | Not found | Do it before the event |
| Twilio inbound field names, `X-Twilio-Signature` behind ngrok, ~15 s timeout, retry semantics | Prior knowledge | Use SDK validator with the exact public URL; ack fast |
| Twilio trial: media to sandbox users; Pakistan restrictions | Not confirmed | Send a test early |
| ngrok CLI flag for dev domain; config path `%LOCALAPPDATA%\ngrok\ngrok.yml`; winget id | Prior knowledge | Check `ngrok help` |
| Playwright Nastaliq print quality; Windows event loop with uvicorn | No primary source | Test in first 20 min |
| fpdf2 + Noto Nastaliq (`language="urd"` tag) | Untested; known PDF-library issue with unencoded Nastaliq glyphs | Naskh fallback |
| Noto fonts OFL license | Not verified on fetched page | Check bundled OFL.txt |
| shadcn/ui + Tailwind + Vite versions; Vite proxy buffering SSE | Not verified | Test built app; EventSource direct to :8000 |
| FastAPI ≥ 0.135 native SSE in the installed version | Version pin | `sse-starlette` fallback |
| Langfuse current major version / OpenInference token capture | Unverified | Optional only |
| `gemini-embedding-001` still current | Possible successor | Optional only |
| OWASP 2026 numbering | From CSA summary | Cite "2025; updated 2026" |
| Thresholds (sanity, high-value credit, confidence, rate limits, duplicate window, clarification cap, sentiment, "did you mean" 0.8/0.1) | Our heuristics; the UX research also found no published values | Tunable in `config/thresholds.yaml` / Settings; tune on `tests/eval_messages.csv` |
| Gemini structured-output parameters: `response_mime_type` + `response_schema` (UX research) vs `response_format` / Interactions API (stack research) | The two research sets cite different doc pages | Pin `google-genai`; use whichever the installed SDK accepts |
| Gemini keeps schema property order (`raw_span` before normalized fields) | Documented for Gemini 2.5; not confirmed for 3.x | Field order still helps readability; check output order once |
| Meta interactive limits (3 buttons/20 chars, 10 rows/24 chars, 72-char description, 60-char header/footer, 4,096-char body) | From official Meta pages via UX research | Unit-test payload lengths |
| Twilio sandbox support for quick-reply buttons | Not researched | Numbered text fallback on Twilio |
| Meta Business API AI policy wording (effective 15 Jan 2026) | From TechCrunch, not Meta's terms page | Scoped bot + owner routing |

---

## 13. Research sources in this repo

| Set | Report | Notes folder | Covers |
|---|---|---|---|
| Tools & stack | `reports/HackSphere kiryana agent build stack.md` | `research_notes/HackSphere kiryana agent build stack/` | STT/OCR for Urdu, orchestration & tool calling, memory & matching, guardrails & privacy, WhatsApp integration, dashboard/PDF/tracing |
| Product, UX & prior art | `reports/WhatsApp Kiryana Agentic Ordering.md` | `research_notes/WhatsApp Kiryana Agentic Ordering/` | Market gap and platforms, open-source/production ordering bots, agent & prompt engineering, WhatsApp UX, formatting and escalation |

---

*Next: read [architecture.md](./architecture.md) end to end. Every member should be able to draw the sequence diagram (§1.3) and the order state machine (§5.2) from memory.*

# Requirements: HackSphere Round 2 Kiryana Order Agent

> Source of truth: `HackShpere Student Brief — Round 2 (1).pdf` (repo root). This file restates every requirement with an ID so tasks, commits and tests can reference it. If this file and the brief disagree, **the brief wins**. Report the mismatch in `decision.md`.
> Related: [plan.md](./plan.md) · [tasks.md](./tasks.md) · [architecture.md](./architecture.md) · [decision.md](./decision.md)

ID scheme: `FR-x.y` functional, `ENG-x` engineering rules, `NFR-x` non-functional, `DQ-x` disqualification guards, `JT-x` judging test sequence, `RB-x` rubric lines.

---

## 1. Core rule

| ID | Requirement | Acceptance |
|---|---|---|
| FR-0.1 | Ask **one clear question at a time**. | Every bot message contains at most one question; issues are queued and only the head is sent (arch §10). |
| FR-0.2 | **Never guess money-affecting details** (item/brand when price differs, quantity, unit, substitute, credit). | Any unresolved money-affecting field produces a question or an owner decision, never a silent default. |

## 2. Functional requirements (brief "System requirements" 1–8)

### FR-1 Multi-input understanding
| ID | Requirement | Acceptance |
|---|---|---|
| FR-1.1 | Accept WhatsApp **text** orders. | Text order produces a structured `Extraction`. |
| FR-1.2 | Accept **voice notes** in Urdu, English and Roman Urdu mixed. | WhatsApp `.ogg/opus` note → transcript + `Extraction`; transcript visible in Trace. |
| FR-1.3 | Accept **handwritten list photos**. | Photo → raw lines + `Extraction`; illegible line → one question about that line. |
| FR-1.4 | Pipeline: speech-to-text / OCR → **language detection** → structured JSON. | Trace shows the three steps as separate spans. |
| FR-1.5 | JSON lines contain `item`, `quantity`, `unit`, `brand`, `confidence`. | Public JSON in Trace uses exactly these field names. |

### FR-2 Customer memory
| ID | Requirement | Acceptance |
|---|---|---|
| FR-2.1 | Store past orders, usual brands, credit balance per customer. | Tables `orders`, `order_versions`, `order_lines`, `ledger_entries`; balance derived from ledger. |
| FR-2.2 | Resolve "same as last time" / "the usual" / line-level references ("wohi doodh jo pichli baar liya tha"). | Lines come from SQL history, not the LLM. |
| FR-2.3 | **Confirm** the resolved history items ("Last time: 2 kg Super Kernel rice, 1 Olper's milk. Same?"). | Confirmation question is sent before the order is confirmed. |
| FR-2.4 | Normalize local units: `dedh = 1.5`, `paao = 250 g`, `darjan = 12`. | Unit table in code/config; Trace span `normalize_units` shows conversions. |

### FR-3 Smart item matching
| ID | Requirement | Acceptance |
|---|---|---|
| FR-3.1 | Fuzzy + semantic matching (e.g. "chawal" → Basmati, Sella, Broken). | Normalizer + RapidFuzz + alias groups (+ optional embeddings). |
| FR-3.2 | Rank candidates by customer history. | Customer with RICE-01 history gets RICE-01 for "chawal". |
| FR-3.3 | Ask **only when the choice changes price**. | Same-price candidates → silent pick; different prices with no clear winner → one question with prices. |

### FR-4 Live stock & price engine
| ID | Requirement | Acceptance |
|---|---|---|
| FR-4.1 | Check live stock before confirming. | Hard re-check inside the confirmation transaction. |
| FR-4.2 | Offer substitutes with the **exact price difference** ("Olper's out of stock. Tarang is Rs 20 cheaper. OK?"). | Diff computed in code from DB prices. |
| FR-4.3 | Bulk discounts. | E.g. 10+ kg rice → Rs 300/kg on all units. |
| FR-4.4 | Daily prices. | New price file → new effective-dated prices used for new lines. |
| FR-4.5 | Credit limits. | `balance + total ≤ limit`, else question/owner decision. |

### FR-5 Post-confirmation edits
| ID | Requirement | Acceptance |
|---|---|---|
| FR-5.1 | Handle "Remove the eggs", "make the rice 5 kg", "deliver tomorrow instead". | Edit ops `remove`, `set_quantity`, `change_delivery` (+ `add`, `replace`). |
| FR-5.2 | Update **only affected lines**, recalculate invoice, adjust stock. | Per-SKU diff; unchanged lines keep locked prices; stock delta moves. |
| FR-5.3 | Send a **highlighted v2**. | WhatsApp diff + v2 PDF with removed/changed/added highlighting. |
| FR-5.4 | If already **`packed`**: warn owner instead of editing. | Order unchanged; `EDIT_AFTER_PACKED` decision; customer informed. |

### FR-6 Catching wrong or risky messages
| ID | Requirement | Acceptance |
|---|---|---|
| FR-6.1 | Quantity sanity: "500 kg sugar" (household) → "That is 500 kg, did you mean 5 kg?" | `QTY_SANITY` per customer type. |
| FR-6.2 | Unit conflicts: "2 anday" vs "2 dozen anday". | `UNIT_CONFLICT` question with both prices. |
| FR-6.3 | Duplicate orders: same order sent twice within 2 minutes. | `DUPLICATE_SUSPECT` question; only one order created unless the customer confirms. |
| FR-6.4 | Price disputes & fraud: large credit order from a new number → owner approval. | `NEW_NUMBER_CREDIT` / `HIGH_VALUE_CREDIT` decision; `PRICE_DISPUTE` → owner. |
| FR-6.5 | Out-of-scope: complaints or general questions → owner. | `COMPLAINT`, `GENERAL_QUESTION`, `OUT_OF_SCOPE` decisions + holding reply. |

### FR-7 Owner dashboard
| ID | Requirement | Acceptance |
|---|---|---|
| FR-7.1 | Live orders board with statuses **new, needs clarification, packed, delivered**. | Four columns; updates live (SSE). |
| FR-7.2 | Low-stock alerts. | Banner + toast when stock ≤ reorder level or 0. |
| FR-7.3 | Daily sales summary. | Summary page with totals, credit, cash, top items. |
| FR-7.4 | "Needs your decision" queue. | List of open decisions with context. |
| FR-7.5 | One-tap approve/correct. | Approve and Correct buttons on each decision. |
| FR-7.6 | Bot learns from owner corrections. | Correction → alias row → same message later matches without a question. |

### FR-8 Outputs
| ID | Requirement | Acceptance |
|---|---|---|
| FR-8.1 | Downloadable **PDF invoice in English and Urdu**. | Two PDFs per version; Urdu renders in Nastaliq (or Naskh fallback), not boxes. |
| FR-8.2 | WhatsApp confirmation. | Template message with items, total, udhaar, delivery. |
| FR-8.3 | Live stock update. | Stock page updates after each confirmed/edited order; exportable stock sheet. |
| FR-8.4 | Daily sales & credit ledger export. | `.xlsx` (+ CSV `utf-8-sig`) with Sales and Credit ledger sheets. |

## 3. Engineering rules (brief "Limits & engineering rules")

| ID | Rule | How we comply |
|---|---|---|
| ENG-1 | **No hardcoded test answers.** Read catalog, stock, customer records and messages from input files/streams. | Importer + seed CSVs; no SKU, price or brief sentence in code, prompts, few-shots or the Whisper vocabulary prompt. |
| ENG-2 | Bring your own model access; keep response latency fast for live judging. | Gemini + Groq keys in `.env`; targets: text ≤ 4 s, voice/photo ≤ 8 s to first reply. |
| ENG-3 | **Code for math, models for language.** LLMs for transcription/extraction/phrasing; deterministic code for stock, discounts, billing. | Schema has no money fields; all math in `domain/` in integer paisa. |
| ENG-4 | **Traceability:** log pipeline steps, extracted JSON, risk flags and token counts in an inspectable trace view. | `traces`/`spans` tables + Trace tab; raw provider usage JSON stored. |

## 4. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 | Every team member can explain architecture, edge-case rules and failure modes (judges draw one member by lot). |
| NFR-2 | Runs on one Windows x64 laptop (Intel iGPU, no NVIDIA assumed): one uvicorn process, SQLite, React served by FastAPI. |
| NFR-3 | Demo survives Wi-Fi or WhatsApp failure: hotspot → Twilio → `/sim` with the same pipeline. |
| NFR-4 | Privacy: no phone/name/balance/history sent to LLMs; masked phones and pseudonymous IDs in traces; consent/bot-disclosure notice. |
| NFR-5 | Security: webhook signature checks; owner actions only behind dashboard PIN/JWT; secrets never committed. |
| NFR-6 | Platform compliance: bot scoped to this shop's ordering/support (Meta Business API AI policy, Jan 2026); official API only. |

## 5. Disqualification guards (brief)

| ID | Rule | Guard |
|---|---|---|
| DQ-1 | Hardcoding test messages or invoices in source code. | ENG-1; review step in `agents.md`; grep check before freeze. |
| DQ-2 | Modifying code after the freeze. | Treat **1:15 PM** as hard freeze (brief also mentions 1:25 PM); submit by 1:00 PM. |
| DQ-3 | Fabricating extraction/token logs. | Tokens only from provider usage fields; "not reported" where absent. |
| DQ-4 | `git status` must be clean and `git log -1` must match the submitted hash at judging. | `.gitignore` for all runtime files; SHA in app footer; DIRTY badge. |

## 6. Judging test sequence (unseen data; our system must pass live)

| ID | Step | Must happen |
|---|---|---|
| JT-1 | Mixed-language voice note + handwritten list photo from **existing** customers, with `dedh`/`paao`/`darjan` and a "same as last time" reference. | Correct transcription/OCR, units normalized, history resolved and confirmed, one question at a time. |
| JT-2 | Order with an **out-of-stock** item → substitute calculation, then a post-confirmation edit **before packing** and one **after `packed`**. | Exact Rs diff; v2 highlighted invoice; second edit blocked + owner alerted. |
| JT-3 | Risky batch: unrealistic household quantity, duplicate within 2 min, large credit from new number, complaint. | `QTY_SANITY`, `DUPLICATE_SUSPECT`, `NEW_NUMBER_CREDIT`, `COMPLAINT` all fire correctly. |
| JT-4 | Export final EN/UR PDF invoice, WhatsApp confirmation, updated stock sheet, daily sales & credit ledger. | All four artifacts downloadable/visible. |
| JT-5 | Judge visits: 3-minute live demo (no slides) of customer chat + owner dashboard; judges inspect PDF, ledger export and logs; one member drawn by lot answers two technical questions. Two judges visit separately. | Repeatable demo (reset between visits); every member rehearsed. |

New catalog prices, stock levels and messages are supplied at judging (→ ENG-1).

## 7. Rubric (100 marks) with requirement links

| ID | Criterion (marks) | Sub-items | Requirements |
|---|---|---|---|
| RB-1 | Multi-Input & Structured Extraction (20) | voice 6 · handwriting 6 · clean JSON 4 · unit normalization 4 | FR-1.x, FR-2.4 |
| RB-2 | Customer Memory & Smart Matching (15) | "same as last time"/"usual" + confirm 6 · rank by history, ask only on price diff 6 · persist owner corrections 3 | FR-2.x, FR-3.x, FR-7.6 |
| RB-3 | Live Stock, Pricing & Order Edits (20) | stock + exact substitute diff 6 · bulk/daily/credit in code 6 · affected lines only + highlighted diff 5 · block packed edits + alert owner 3 | FR-4.x, FR-5.x |
| RB-4 | Risk & Anomaly Guardrails (20) | qty sanity 4 · unit conflict 4 · duplicate 2 min 4 · new-number credit 4 · complaints/out-of-scope routing + one question at a time 4 | FR-6.x, FR-0.1 |
| RB-5 | Owner Dashboard & Outputs (15) | board/low-stock/summary/decision queue 8 · EN/UR PDF, WhatsApp confirmation, stock update, ledger export 7 | FR-7.x, FR-8.x |
| RB-6 | Presentation & Understanding (10) | 3-min demo without slides 4 · drawn member explains architecture, edge cases, failure modes 6 | JT-5, NFR-1 |

**Tie-breaks in order:** RB-4 → RB-3 → RB-1. Build and test those first.

## 8. Sample data (seed only; judges replace it)

Stored as input files in `seed/` (never in code). See README §5.8 for the full table. Key facts used in tests (tests read them from `seed/` files, not literals in app code):
- Catalog: RICE-01 Super Kernel Basmati Rs 320/kg (10+ kg Rs 300, stock 45 kg) · RICE-02 Sella Rs 270/kg (10+ kg Rs 255, 30 kg) · MILK-01 Olper's 1L Rs 290 (12+ Rs 280, **0 packs**) · MILK-02 Tarang Tea Whitener 1L Rs 270 (12+ Rs 260, 24 packs) · EGG-01 Farm Fresh Eggs Rs 360/dozen (Rs 30/egg, 15 dozen) · SUG-01 White Refined Sugar Rs 155/kg (25+ kg Rs 148, 120 kg).
- Customer: Tariq Mahmood, +92-300-5550192, household, limit Rs 5,000, balance Rs 1,200; last order 3 days ago: 2 kg RICE-01, 1 pack MILK-01.
- Expected results for the sample scenarios: v1 = Rs 1,450 (rice 640 + eggs 540 + Tarang 270), credit 2,650/5,000; v2 after "rice 5 kg, remove eggs" = Rs 1,870, credit 3,070; "deliver tomorrow" after packed → owner warning; risky batch as in JT-3 (500 kg cheeni → "5 kg?", duplicate within 90 s, new number Rs 18,000 on credit → owner, "Kal wale anday kharab niklay thay" → complaint to owner).

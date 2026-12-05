# plan.md: build plan for HackSphere Round 2

> What we build, in what order, and how we know we're on track. Tasks per person: [tasks.md](./tasks.md). Working rules for humans and coding agents: [agents.md](./agents.md). Requirements: [requirements.md](./requirements.md). Design: [architecture.md](./architecture.md). Decisions: [decision.md](./decision.md). UI rules: [design.md](./design.md).

---

## 1. Goal

Ship a working, explainable **agentic WhatsApp ordering + shop operations system** for a kiryana/wholesale store that passes the judges' unseen 4-part test sequence live (requirements.md JT-1…JT-4) and scores across all six rubric areas. Priorities follow the tie-breaks: **Risk guardrails → Stock/edits → Multi-input extraction**.

The core rule shapes every task: **one clear question at a time; never guess money**. The design rule is **LLM proposes, code disposes**.

## 2. Team and split

| Person | Owns | First deliverable (M0, 10:20) |
|---|---|---|
| **Ubaid** | Data model, importer/seed, deterministic domain engine (units → matching → memory → pricing/stock/credit → risk → questions → FSM → edits/versions → owner actions → read models) | Skeleton app, all DB tables, shared files, `domain/engine.py` stub |
| **Adeel** | LLM pipeline (text/voice/photo → `Extraction`), LLM router + fallback, orchestrator, safety, trace, reply templates + validator, PDF invoices, exports | LLM smoke test with real usage, `Extraction` schema, orchestrator/tracer/render stubs |
| **Ismail** | All UI (dashboard + `/sim` chat) and WhatsApp integration (Meta/Twilio/sim adapters, media, interactive buttons/lists, outbound), owner API + auth, SSE | Frontend shell served by FastAPI, channel contract, Meta webhook verified through ngrok |

Everyone uses coding agents, pushes to `main` after **every** task, and pulls before starting the next (agents.md §2).

## 3. Before the event (accounts and installs only; confirm with organizers, D-030)

| Who | Item |
|---|---|
| Ismail | Meta developer app + WhatsApp test number, **System User permanent token**, allow-list team phones + spare "new number" SIM (keep 1 slot free for a judge), webhook verify token; Twilio sandbox joined on team phones; ngrok account + static dev domain |
| Adeel | Groq + Gemini API keys (check free-tier limits in AI Studio / Groq console), Groq Zero Data Retention on; `playwright install chromium`; Noto Nastaliq Urdu + Noto Naskh Arabic fonts downloaded; record 2–3 Roman Urdu voice notes and photograph 2 handwritten lists (team-written, not the brief's text) |
| Ubaid | Python 3.12, Node LTS, ffmpeg on the demo laptop; `pip download`/npm cache warm; `PYTHONUTF8=1`; repo cloned on all three laptops |
| All | Read `agents.md`, `tasks.md`, `requirements.md`; each person sets up their coding agent with the repo |

## 4. Timeline (build window 10:00 AM–1:00 PM)

| Time | Phase | Ubaid | Adeel | Ismail | Gate |
|---|---|---|---|---|---|
| 10:00–10:20 | **Contracts + skeleton** | U1 | A1 | I1 | **M0** |
| 10:20–11:15 | **Text vertical slice** | U2, U3, U4, U5, U6 | A2, A3, A4 | I2, I3 | **M1** (11:15) |
| 11:15–12:05 | **Breadth: all judged features** | U7, U8, U9 | A5, A6, A7, A8, A9 | I4, I5, I6, I7 | **M2** (12:05) |
| 12:05–12:35 | **Real WhatsApp + new-data drill + polish** | U10 | A10 | I8, I9 | **M3** (12:35) |
| 12:35–12:50 | **Bug fixes only** | U11 | A11 | I10 | **M4** (12:50) |
| 12:50–1:00 | **Final commit + submit** | full rehearsal on reset DB; `git status` clean; push; submit link + `git log -1` hash | | | submitted by 1:00 |
| 1:00–1:15 | Buffer before the hard freeze (D-025) | no code changes unless submission failed | | | |
| 1:40–3:00 | Judging | demo + Q&A; never edit code | | | |
| 3:10 / 3:30 | Results / prizes | | | | |

## 5. Milestones and exit criteria

| Milestone | Exit criteria (all true, checked together by the three of us) | If missed |
|---|---|---|
| **M0** 10:20 | App boots, `/health` 200 with git SHA; all tables; contracts + stubs pushed; Meta webhook verified; smoke test prints real Groq + Gemini usage; frontend shell served | Fix the blocker together for ≤ 10 min, then continue with stubs |
| **M1** 11:15 | Seeded customer's text order on `/sim` → one substitute question as buttons → tap → Confirm summary → `confirmed` with the correct seed total; Board shows it live; trace shows real LLM tokens + 0-token code steps | Cut embeddings, Prompt Guard, phrasing; keep going on the vertical slice before breadth |
| **M2** 12:05 | JT-1…JT-4 pass on `/sim`: voice, photo, history ref, units, substitute, v2 PDF, packed block, risk batch, decision approve/correct, EN/UR PDF, exports | Apply the cut list (README §7) in order; risk rules and edits are never cut |
| **M3** 12:35 | Same on real WhatsApp phones; Twilio/sim switch works; modified catalog imported and used; 3-min demo timed | Demo on `/sim` + one real phone; document the fallback honestly |
| **M4** 12:50 | Only fixes since M3; `pytest -q` green; `git status --porcelain` empty after rehearsal; brief-sentence grep and secret scan empty; final commit pushed | Submit the last green commit; never submit a dirty tree |

## 6. Dependency map (why we don't block each other)

```mermaid
flowchart LR
  subgraph M0["M0 contracts (10:20)"]
    C1["channels/base.py<br/>Ismail"]; C2["pipeline/schemas.py<br/>Adeel"]; C3["domain/engine.py stub<br/>Ubaid"]; C4["tracer + render stubs<br/>Adeel"]; C5["events/sse.py stub<br/>Ismail"]; C6["models + main.py<br/>Ubaid"]
  end
  C6 --> U2["U2-U6 domain"]
  C2 --> U2
  C4 --> U2
  C1 --> A4["A4 orchestrator"]
  C3 --> A4
  C5 --> A4
  C2 --> A3["A2-A3 extraction"]
  C1 --> I2["I2 sim + outbound"]
  C6 --> I3["I3 board"]
  U2 --> M1{{"M1 vertical slice"}}
  A4 --> M1
  A3 --> M1
  I2 --> M1
  I3 --> M1
```

Rules that keep it parallel:
- Contracts are frozen after M0 unless a `decision.md` entry changes them.
- Until a dependency is pushed, code against the stub or a local fake in your own tests.
- Shared files (`requirements.txt`, `.env.example`, `.gitignore`, router lines in `main.py`, `tasks.md`) are append-only.

## 7. Risks and mitigations

| Risk | Likelihood | Mitigation | Owner |
|---|---|---|---|
| Model IDs / SDK shape changed (2026 churn) | High | A1 smoke test first; IDs in `.env`; D-031 records what works | Adeel |
| Groq 8K TPM free-tier limit during demo | Medium | Small fixed prompt, top-K candidates, cache, fallback to Gemini | Adeel |
| Meta token expiry / judge phone not allow-listed | Medium | System User token; free allow-list slot; Twilio join QR; `/sim` | Ismail |
| Urdu PDF renders boxes/blank | Medium | Test in A8 first hour; Naskh → fpdf2 → browser print fallback | Adeel |
| Merge conflicts on `main` | Medium | Folder ownership, small commits, pull before push, append-only shared files | All |
| Domain engine late (largest area) | Medium | U-tasks ordered by M1 needs; Adeel/Ismail use the stub until then; risk rules before polish | Ubaid |
| Venue Wi-Fi drops | Medium | Phone hotspot; ngrok dev domain survives; `/sim` works offline for the UI | Ismail |
| `git status` dirty at judging | Low (fatal) | `.gitignore` in U1; runtime dirs only; `npm ci`; DIRTY badge | All |
| Hardcoding accusation | Low (fatal) | No brief sentences in app code/prompts; new-data drill in U10 | All |
| Drawn member can't explain a part | Medium | Every member rehearses the 60-second pitch, edge cases and failure modes (README §11) during 12:50–1:00 and before judging | All |

## 8. Demo preparation (owner: Ismail, with all)

- The 3-minute script is in README §8.2. Rehearse once at M3, once after submission.
- Phones: P1 = existing seeded customer, P2 = spare "new number" SIM (allow-listed, not in the DB), P3 = judge slot.
- `reset-demo` between the two judge visits.
- Every member can answer the Q&A in README §11 and point to architecture §16 for failure modes.

## 9. Submission checklist (12:50–1:00)

1. Everyone pushed; everyone ran `git pull --rebase origin main`; the demo laptop has the final commit.
2. `pytest -q` green; `cd frontend && npm ci && npm run build`.
3. Full rehearsal on a reset DB (JT-1…JT-4 quickly).
4. `git status --porcelain` → nothing. `grep` for brief sentences under `backend/app/` → nothing. Secret scan → nothing.
5. `git log -1 --format=%H` → paste into the submission form with the repo link. Check the app footer shows the same SHA.
6. **No further commits, pushes or edits.**

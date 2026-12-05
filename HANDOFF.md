# HANDOFF: continue in Claude Code

> Written 2026-12-05 ~12:15 PKT at the end of the planning session. Status: **planning complete, no application code yet.** The next step is the build itself (tasks.md, starting with U1 / A1 / I1).

## 1. Project in one paragraph
HackSphere Round 2 (GDG on Campus COMSATS Attock) final round. We're building an agentic WhatsApp order-taking and shop-operations system for a kiryana/wholesale store. It takes text, voice notes (Urdu/English/Roman Urdu) and handwritten list photos; resolves "same as last time"; matches items; checks live stock, prices, bulk discounts and credit in code; handles post-confirmation edits with a highlighted v2 invoice (blocked once packed); catches risky messages; and gives the owner a live dashboard with one-tap decisions, EN/UR PDF invoices, exports and an honest token trace. Core rule: **one question at a time, never guess money**. Design rule: **LLM proposes, code disposes**.

## 2. Stack (decided; see decision.md)
- Python 3.12 + FastAPI + Pydantic v2 + SQLModel on SQLite (WAL); money in integer paisa. React (Vite + TS + Tailwind + shadcn/ui + TanStack Query), built and served by FastAPI (one process, one port).
- No agent framework: one structured-output LLM call per message, plus a hand-written FSM.
- Models:
  - Text: Groq `openai/gpt-oss-20b` (strict JSON) → `gpt-oss-120b` → Gemini Flash-Lite.
  - Voice: Gemini audio in parallel with Groq `whisper-large-v3`.
  - Photo: Gemini Flash-Lite vision → Groq qwen vision.
  - **Re-verify all model IDs first** (A1).
- Channels: real WhatsApp via Meta Cloud API (test number, System User token, ngrok static domain); Twilio sandbox and the built-in `/sim` chat as fallbacks behind one adapter interface. Interactive reply buttons/lists.
- Urdu PDF via HTML + Playwright Chromium + Noto Nastaliq Urdu. Exports via XlsxWriter + CSV `utf-8-sig`. Custom SQLite trace table holding real provider token counts.
- Dev laptop: Windows x64, Intel iGPU (no NVIDIA assumed), RAM unknown.

## 3. Files and what each is for (read in this order)
| File | Purpose |
|---|---|
| `CLAUDE.md` | Claude Code entry point; imports `agents.md` |
| `agents.md` | **Rules for every coding agent**: git workflow (main only, pull before / push after every task), folder ownership, interface contracts, non-negotiable rules, definition of done |
| `tasks.md` | Parallel tasks for **Adeel (A1–A11)**, **Ubaid (U1–U11)**, **Ismail (I1–I10)** with milestones M0–M4, acceptance checks, template-key registry, Requests section |
| `plan.md` | Timeline 10:00–1:00, milestone gates, dependency map, risks, submission checklist |
| `requirements.md` | Every brief requirement with IDs (FR, ENG, NFR, DQ, JT, RB) |
| `decision.md` | 30 decisions (D-001…D-030); D-015, D-025, D-030 are **Open** |
| `design.md` | Anti-AI UI rules + self-check (Ismail to extend) |
| `README.md` | Main overview: features, rubric matrix, stack, Windows setup, repo hygiene, demo script, 54 edge cases, Q&A prep, build-day verification list |
| `architecture.md` | Detailed design: diagrams, data model, extraction schema, state machines, pipeline stages, matching, units, pricing (worked sample Rs 1,450 → 1,870), risk engine, guardrails/privacy, WhatsApp adapters, dashboard, outputs, trace, failure matrix, env vars, prior-art patterns |
| `HackShpere Student Brief — Round 2 (1).pdf` | The brief (source of truth) |
| `reports/`, `research_notes/` | Two research sets: tools/stack, and product/UX/prior art |

## 4. Open items for the team
- [ ] **D-025 freeze time:** 1:15 vs 1:25 PM. Ask the organizers; default 1:15, submit by 1:00.
- [ ] **D-030 pre-event work:** confirm whether accounts/installs before 10:00 are allowed (code is written in the window regardless).
- [ ] **D-015 board columns:** Ismail confirms or changes the mapping.
- [ ] **Before 10:00 (plan.md §3):** Meta app + System User token + allow-listed phones (keep 1 slot for a judge), Twilio sandbox join, ngrok static domain, Groq/Gemini keys + Groq ZDR, `playwright install chromium`, fonts, team-recorded voice notes/photos (not the brief's sentences).
- [ ] Check the laptop's RAM; set `LOCAL_STT_ENABLED=false` if tight.

## 5. How to start in Claude Code
```powershell
git clone https://github.com/mrismail-m/hack_sphere_final.git
cd hack_sphere_final
git pull --rebase origin main
claude
```
First prompt for each teammate's session:
```
Read CLAUDE.md, agents.md and tasks.md. I am <Adeel|Ubaid|Ismail>.
Start my first open task (<U1|A1|I1>). Follow agents.md exactly: pull before you start,
only touch files I own, meet the acceptance checks, tick the task in tasks.md,
commit as "[TASK-ID] ...", pull --rebase, and push to main.
Ask me before doing anything outside the task.
```
After each task: `Continue with my next open task in tasks.md.`

## 6. Things a fresh session must not get wrong
- **Disqualification risks:**
  - Never put brief sentences, SKUs, prices or customer data in app code, prompts, few-shots or the Whisper prompt; read data from `seed/`/`inputs/`.
  - Never estimate token counts.
  - Keep `git status` clean (runtime files go only in ignored `data/`, `outputs/`, `logs/`).
  - No edits after the freeze.
- Money only in `domain/` code, integer paisa; the LLM schema has no money fields.
- Owner actions only in the JWT-protected dashboard, never via WhatsApp.
- Only `main`; pull before, push after every task; never force-push.

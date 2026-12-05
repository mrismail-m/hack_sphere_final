</Research Scout>
<Agent and Prompt Engineering Best Practices (2024–2026)>
## 1. What are the recommended agent architecture patterns from Anthropic ("Building Effective Agents"), OpenAI, LangGraph, or Vercel AI SDK for workflows combining LLM extraction with deterministic code/state machines?

### Takeaway
Anthropic, OpenAI, LangGraph, and the Vercel AI SDK converge on **deterministic code-driven workflows over open-ended autonomous loops** for production extraction and business-logic pipelines. LLMs should be confined to bounded, schema-enforced extraction or routing steps (`strict: true`, Pydantic/Zod `Output.object()`), while state transitions, math, inventory checks, and side effects execute in deterministic application code or state-machine nodes.

### Cited Findings
- [T1] Anthropic distinguishes **workflows** (LLMs and tools orchestrated through predefined code paths) from **agents** (LLMs dynamically directing their own processes), recommending developers start with the simplest solution and use workflows for predictability and consistency on well-defined tasks (2024-12-19, updated 2026-10-09) — [Building effective agents — Anthropic](https://www.anthropic.com/research/building-effective-agents)
- [T1] Anthropic identifies five composable workflow patterns: **Prompt Chaining** (sequential steps with programmatic validation gates), **Routing** (classify input to specialized downstream handlers), **Parallelization** (**Sectioning** independent subtasks or **Voting** for higher-confidence checks, e.g., separating guardrails from core generation), **Orchestrator-Workers**, and **Evaluator-Optimizer** (2024-12-19) — [Building effective agents — Anthropic](https://www.anthropic.com/research/building-effective-agents)
- [T1] Anthropic advises starting directly with LLM APIs rather than heavy agent frameworks, noting frameworks add abstraction layers that obscure prompts and responses and complicate debugging (2024-12-19) — [Building effective agents — Anthropic](https://www.anthropic.com/research/building-effective-agents)
- [T1] OpenAI's multi-agent cookbook demonstrates using **Structured Outputs** (JSON Schema / Pydantic models) as deterministic handoff and routing payloads between specialized agents and orchestrator code, eliminating brittle regex/JSON parsing (2024-08-06) — [Structured Outputs for Multi-Agent Systems — OpenAI Cookbook](https://developers.openai.com/cookbook/examples/structured_outputs_multi_agent)
- [T1] Vercel AI SDK (AI SDK 6) unifies structured generation into `generateText` and `streamText` via `Output.object({ schema })` backed by Zod, enabling type-safe multi-step tool-calling workflows (`maxSteps`) that terminate in a validated structured object — [Generating Structured Data — Vercel AI SDK](https://ai-sdk.dev/docs/ai-sdk-core/generating-structured-data)
- [T1] LangGraph models stateful agent workflows as explicit graphs (`StateGraph`) backed by persistent checkpointers (e.g., SQLite/Postgres), ensuring state transitions are deterministic and resumable across pauses — [Human-in-the-loop — LangChain Docs](https://docs.langchain.com/oss/python/langchain/frontend/human-in-the-loop)

### Inferences
- For a WhatsApp Kiryana ordering system, Anthropic's **Routing + Prompt Chaining** pattern fits best: (1) multimodal/text extraction LLM produces a strict JSON order draft (`item`, `quantity`, `unit`, `brand`, `confidence`), (2) deterministic code validates SKUs, checks stock, and computes totals, and (3) a deterministic state machine decides whether to clarify, confirm, or escalate to the shop owner.
- Keeping arithmetic, pricing, and inventory deduction outside the LLM completely eliminates hallucinated math and preserves auditability.

### Gaps
- OpenAI's standalone "A Practical Guide to Building Agents" redirect returned HTTP 404 during URL resolution, so its exact wording on turn limits and exit conditions could not be verified from the primary PDF/page and is omitted from `[T1]` citations.

## 2. What prompt engineering best practices maximize accuracy for structured JSON extraction (`item`, `quantity`, `unit`, `brand`, `confidence`), multilingual/code-switched text (Urdu/Roman Urdu/English), and multimodal OCR/audio?

### Takeaway
Maximize extraction accuracy by combining **constrained decoding via JSON Schema** (Gemini `response_schema`, OpenAI `strict: true`, or Zod `Output.object()`) with **key-ordered schemas**, **explicit cross-modality reconciliation rules**, **low temperature (`0.0–0.2`)**, and **domain-specific few-shot examples** that address Roman Urdu's lack of standardized orthography, phonetic spelling variance, and Urdu postposition stripping.

### Cited Findings
- [T1] Google's Gemini API supports full JSON Schema (`anyOf`, `$ref`, Pydantic, Zod) for Structured Outputs and preserves **implicit property ordering** matching the schema key order on Gemini 2.5 models, improving extraction predictability for data extraction and agent communication (2025-11-05, updated 2026-01-07) — [Improving Structured Outputs in the Gemini API — Google Blog](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-api-structured-outputs/)
- [T1] Google AI Studio's Structured Outputs documentation specifies passing `response_mime_type="application/json"` and `response_schema` (Pydantic/Zod) in `GenerateContentConfig` to enforce schema adherence at generation time — [Structured outputs — Gemini API | Google AI Studio](https://aistudio.google.com/docs/structured-output)
- [T1] Gemini supports passing raw audio and image bytes natively in the same `contents` array (`types.Part.from_bytes`), bypassing multi-hop Whisper + separate OCR + text-parsing pipelines when cross-referencing spoken intent against visual documents — [Structured outputs — Gemini API | Google AI Studio](https://aistudio.google.com/docs/structured-output)
- [T1] Research on the ERUPD dataset (75,146 English–Roman Urdu sentence pairs) documents that Roman Urdu lacks standardized orthography, exhibits high phonetic variability, relies heavily on contextual meaning, and frequently code-switches intra-sententially with English — factors that degrade standard NLP pipelines without targeted prompt engineering and human-refined examples (2024-12) — [ERUPD - English to Roman Urdu Parallel Dataset — arXiv](https://arxiv.org/html/2412.17562v1)
- [T1] Anthropic emphasizes treating tool/schema definitions as user interfaces: clear field descriptions, explicit constraints, and well-structured schemas substantially improve extraction and tool-use reliability (2024-12-19) — [Building effective agents — Anthropic](https://www.anthropic.com/research/building-effective-agents)

### Inferences
- **Schema design for Kiryana extraction:** Place `raw_span` or `normalized_transcript` before `item`, `quantity`, `unit`, `brand`, and `confidence` in the JSON schema so Gemini 2.5's property-ordering preservation lets the model anchor on the observed text/audio before emitting normalized fields and a calibrated `confidence` score (`0.0–1.0` or `high`/`medium`/`low`).
- **Multimodal reconciliation rule:** When a customer sends both a handwritten list photo and a voice note, instruct the model explicitly in `system_instruction` to use audio for intent/corrections and image OCR for item lists, and to emit `null` (never guess) when a quantity or brand is illegible or muffled.
- **Code-switching & Roman Urdu normalization:** Include 3–5 few-shot examples in the system prompt covering phonetic variants (e.g., *chawal/chaawal*, *cheeni/chini*, *pao/paao*, *aadha kilo*, *dozen*), English/Urdu mixing (*"2 pack Tapal Danedar bhej dein"*), and postposition stripping (*ko, ka, ki, ke, wala*) so extracted `item` strings map cleanly to deterministic SKU lookup tables.
- **Latency & cost:** Native multimodal extraction in a single Gemini Flash call avoids cascading Whisper + OCR + LLM latency on WhatsApp voice notes and photos.

### Gaps
- No primary benchmark was found comparing Gemini native audio+vision extraction accuracy vs. Whisper + dedicated OCR specifically on noisy Roman Urdu Kiryana voice notes or handwritten Urdu/English grocery lists.
- Self-reported LLM `confidence` fields are known to be poorly calibrated without empirical threshold tuning on a held-out eval set; primary vendor calibration benchmarks for Urdu/Roman Urdu extraction were not located.

## 3. How should an agent implement "one question at a time" clarification, human-in-the-loop (HITL) escalation, and learning from owner corrections without prompt bloat or hallucinated math?

### Takeaway
Implement "one question at a time" clarification using an **explicit structured slot state** managed by code (not free-form chat history), enforce **HITL approval gates** via durable state-machine interrupts (`interrupt()` / `Command(resume=...)` or deterministic status flags) before any stock mutation or order confirmation, and store owner corrections in a **structured external alias/dictionary table** retrieved on demand rather than appending examples into the system prompt.

### Cited Findings
- [T1] LangGraph implements HITL via **persistent checkpointers** (Postgres/SQLite), **static breakpoints** (`interrupt_before`), and **dynamic interrupts** (`interrupt(payload)`), suspending execution and resuming cleanly with `Command(resume=response)` from frontend or messaging UIs — [Human-in-the-loop — LangChain Docs](https://docs.langchain.com/oss/python/langchain/frontend/human-in-the-loop)
- [T1] Anthropic highlights **context engineering**—carefully managing what enters the context window over long-running sessions to prevent degradation and token bloat—and separating **read-only tools** from **write actions** with human checkpoints when encountering blockers or high-stakes decisions (2024-12-19) — [Building effective agents — Anthropic](https://www.anthropic.com/research/building-effective-agents)
- [T1] Anthropic's **Sectioning** (parallelization) and **Evaluator-Optimizer** patterns support isolating validation/guardrail checks from the primary extraction prompt so rules do not bloat a single monolithic prompt (2024-12-19) — [Building effective agents — Anthropic](https://www.anthropic.com/research/building-effective-agents)

### Inferences
- **One-question-at-a-time state machine:** Maintain an explicit `OrderDraft` state object in DB/Redis (`items[]`, `ambiguous_slots[]`, `clarification_count`). Deterministic code selects the single highest-priority unresolved slot (e.g., missing unit on *"2 Tapal"* -> ask *"Choti pack ya bara pack?"*) and constrains the response generator to ask only that one question. Hard-cap clarification turns (e.g., max 2–3 turns) before escalating to the shop owner.
- **HITL escalation triggers:** Trigger an interrupt/owner-approval state deterministically in code when: (a) item `confidence` is below threshold, (b) SKU fuzzy-match score is ambiguous, (c) requested quantity exceeds stock or credit/udhaar limit, or (d) total order value exceeds a store threshold. Never let the LLM decide on its own to bypass stock/credit checks.
- **Learning from owner corrections without prompt bloat:** When a shop owner corrects an extraction (e.g., *"bhindi = Ladyfinger 1kg"* or *"lal wala Surf = Surf Excel 500g"*), write the mapping `(raw_phrase, normalized_sku_id, store_id)` to a structured **store alias dictionary** in the database. Apply exact/fuzzy dictionary lookup deterministically *before* or *alongside* LLM extraction, or inject only the top-K retrieved store aliases for the current message—keeping the base system prompt fixed-size and zero-bloat.
- **Zero hallucinated math:** All unit conversions (e.g., *1 pao = 250g*), line-item subtotals, discounts, and udhaar balances must execute in deterministic TypeScript/Python code after extraction, never inside LLM generation.

### Gaps
- Primary production postmortems quantifying optimal confidence thresholds or max clarification turns in WhatsApp commerce bots were not retrieved within the tool budget.

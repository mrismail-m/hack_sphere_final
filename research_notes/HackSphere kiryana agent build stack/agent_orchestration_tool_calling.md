# Agent orchestration, tool calling and structured output for a Python WhatsApp ordering agent (Gemini + Groq), as of December 2026

Research date: 2026-12-05. Retrieval dates are noted where the fetch tool reported them. Several Google and Groq docs pages came back as cached copies a few weeks old (Google pages were retrieved 2026-11-02). **The model line-ups in both providers have changed a lot since 2025. Llama 4, Kimi K2 and Qwen3-32B are gone from Groq, and Gemini 2.0 is shut down. The team must re-check model IDs on the day of the hackathon.**

---

## Q1. Framework comparison: plain Python + Pydantic + SDKs vs PydanticAI vs LangGraph vs Google ADK vs OpenAI Agents SDK (with LiteLLM) vs Instructor

### Takeaway
For a 3-hour build where every team member must explain the architecture, the best fit is **plain Python + Pydantic + the two provider SDKs (`google-genai`, `groq`), with an explicit state machine in your own code**. Optionally add Instructor or PydanticAI to get validation retries and a provider switch. Anthropic's guidance says to start with the LLM APIs directly. The workload here is a fixed workflow (classify, extract, validate, then deterministic code), not an open-ended agent. Graph and agent frameworks (LangGraph, ADK, OpenAI Agents SDK) add concepts the team would then have to explain, and buy little for this case.

### Cited Findings
- Anthropic defines the two terms. "Workflows are systems where LLMs and tools are orchestrated through predefined code paths." "Agents, on the other hand, are systems where LLMs dynamically direct their own processes and tool usage." — [Anthropic, Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
- "we recommend finding the simplest solution possible, and only increasing complexity when needed." "We suggest that developers start by using LLM APIs directly." Frameworks "can also make it tempting to add complexity when a simpler setup would suffice." — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- Agents fit "open-ended problems where it's difficult or impossible to predict the required number of steps". "The autonomous nature of agents means higher costs, and the potential for compounding errors." — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- Routing "classifies an input and directs it to a specialized followup task". Prompt chaining trades "latency for higher accuracy, by making each LLM call an easier task." — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- PydanticAI supports Google Gemini (`google:` prefix, plus `google-interactions:`), Vertex (`google-cloud:`) and Groq (`groq:`). Model strings take the form `<provider>:<model>`. It has a `FallbackModel` class / `ModelFallback` capability for falling back across models. It offers Native Output (needs JSON-schema support) and Tool Output (needs tool support). If a model profile lacks the needed feature, it raises `ModelFeatureUnsupportedError` before sending, and a fallback model can move on to the next candidate. Instrumentation goes through Logfire / an `InstrumentedModel` wrapper (OpenTelemetry spans). — [PydanticAI models overview](https://pydantic.dev/docs/ai/models/overview/) (retrieved 2026-12-05; the FallbackModel code sample was truncated in the fetch)
- Instructor lists Groq, "Google Gemini API" and "Google Gen AI SDK" as integrations. The client is created with `instructor.from_provider("provider/model")`. — [Instructor integrations](https://python.useinstructor.com/integrations/) (the page did not show modes or `max_retries` details)

### Inferences
- **Recommended stack:** FastAPI + Pydantic v2 models for every LLM output + one thin `llm.py` module with `extract(message, context) -> ExtractionResult` and `phrase(facts) -> str`. Each function tries Groq first and Gemini second (or the reverse) and records tokens and latency to a trace table. The whole team can understand and explain this file. No framework concepts (graphs, runners, sessions, handoffs) need defending to judges.
- **PydanticAI** is the best "framework" option if the team wants one. It natively covers both providers, gives typed outputs with validation retry, has a built-in fallback model and offers OpenTelemetry/Logfire tracing. The cost is one more abstraction, plus the risk of API changes. Its fallback-on-unsupported-feature behavior matters here because Groq strict mode is only on some models (see Q3).
- **Instructor** is a lighter alternative to PydanticAI. It only does "Pydantic model out with retries", which is all the extraction step needs.
- **LangGraph:** its state graph maps naturally onto the order FSM, and it has checkpointing. But the FSM here is small enough to be a Python `dict`/`Enum` plus a `transition()` function. LangGraph adds a learning curve that does not fit a 3-hour window or the "everyone can explain it" rule. No LangGraph docs were fetched this session.
- **Google ADK / OpenAI Agents SDK + LiteLLM:** both are built around the LLM driving tool loops (agents, handoffs). That is the opposite of "code for math, LLM proposes, code disposes". With Groq they also need a LiteLLM shim, which adds another failure point. Not recommended. The ADK docs fetch redirected to adk.dev and was not followed, so this is not verified.

### Gaps
- No primary-source verification this session of LangGraph, Google ADK or OpenAI Agents SDK current Groq/Gemini support or caveats (tool-call budget). The ADK models page now lives at https://adk.dev/agents/models/.
- No 2025–2026 independent benchmark comparing build time or latency overhead of these frameworks was found.
- PydanticAI `FallbackModel` code and Instructor mode names / `max_retries` semantics were not captured verbatim.

---

## Q2. Design pattern: deterministic FSM with the LLM as extractor/classifier/phraser vs an LLM driving via tool calls; "LLM proposes, code disposes"; enforcing one question at a time

### Takeaway
Use a **deterministic per-order state machine owned by code**. On each inbound message, the LLM makes one structured-output call that returns `intent` plus proposed order lines and edits. Code validates the proposal against catalog, stock, price, history and risk rules, then decides the next state and the single next question. The LLM only phrases replies from facts that code has already computed. This is Anthropic's "routing + prompt chaining workflow", not an autonomous agent.

### Cited Findings
- Agents bring "higher costs, and the potential for compounding errors". Workflows use "predefined code paths". — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- "Carefully craft your agent-computer interface (ACI) through thorough tool documentation and testing". "Poka-yoke your tools": change the arguments so that mistakes are harder to make. — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- Gemini structured output "guarantees syntactically valid JSON, not semantic correctness, so validate values in your application." — [Gemini structured output docs](https://ai.google.dev/gemini-api/docs/structured-output)

### Inferences (design proposal; not from a single source)
- **Order states:** `collecting → needs_clarification → awaiting_confirmation → confirmed → packed → out_for_delivery → delivered`, plus `cancelled` and `owner_review` (a side state used when a risk flag fires). Store `state`, `version` (v1, v2, ...) and `lines[]` on the order row. Allowed transitions live in one dict. Any intent not allowed in the current state goes to a polite reply or to the owner.
- **Pending-question queue (one question at a time):** code builds a list of `Issue` objects, each with `{kind, line_id, question_key, options, affects_price: bool}`. Kinds are ambiguous_variant, missing_qty, unit_conflict, out_of_stock_substitute, confirm_usual and confirm_order.
  - Only issues with `affects_price=True`, or that block fulfilment, become questions. For example, chawal → Basmati vs Sella is asked only if the prices differ. If they cost the same, pick the default and mention it.
  - Sort by priority, persist the queue on the conversation, and send **only the head**.
  - The next user message is interpreted *in the context of the head question*: pass `pending_question` to the extractor so "haan" or "2nd wala" resolves to it.
  - Pop the head on resolution and recompute. Ask for confirmation only when the queue is empty.
- **Money never comes from the LLM.** The LLM returns item text, quantity, unit, brand hint and confidence. Code maps them to SKUs (fuzzy match plus a synonyms table: chawal→rice, anday→eggs, cheeni→sugar), and code computes prices, discounts and price differences for substitutes. The phrasing LLM gets a facts JSON (`{"sub": "Sella 5kg", "diff_pkr": -150}`) and must not invent numbers.
  - A cheap guard: regex all numbers in the generated reply and check that each appears in the facts JSON. If not, fall back to a template.
- **Confidence gating:** `confidence < 0.7`, or any field null on a money-affecting attribute, creates an Issue. Never auto-fill.
- **Post-confirmation edits:** intent `edit` with ops such as `[{op: remove|set_qty|change_delivery, line_ref, value}]`. Code applies a diff to a copy of the lines, bumps the version, regenerates the invoice as v2 and logs the diff.
  - If `state in {packed, out_for_delivery}`, do not apply the edit. Create an owner-queue item instead, and tell the customer it was sent to the shop owner.
- **Risk rules** run in code before any reply. Each one sets a flag:
  - quantity sanity (z-score or a per-SKU max)
  - unit conflict (e.g. "2 dozen rice")
  - duplicate (same customer + same line hash within 120 s)
  - new number + credit + total > threshold
  - intent `complaint`, `price_dispute` or `out_of_scope` → owner
- **Why not LLM-driven tool loops:** each tool round-trip adds an LLM call, which means latency, rate-limit consumption (see Q5) and nondeterminism. Groq structured outputs also cannot be combined with tool use (Q3). A single structured extraction call followed by code is faster and easier to trace and explain.

### Gaps
- No published 2025–2026 case study of a WhatsApp ordering bot using this exact pattern was retrieved. The design above is synthesized from the Anthropic guidance and the brief.

---

## Q3. Tool calling and structured outputs: Gemini (google-genai) and Groq — models, parallel calls, schema strictness, validation/retry

### Takeaway
Use **structured output (JSON schema) rather than function calling** for extraction on both providers.
- **Groq:** `response_format={"type":"json_schema","json_schema":{..., "strict": True}}` with `openai/gpt-oss-20b` or `openai/gpt-oss-120b` gives constrained decoding. The schema must list every property as required (optional = nullable) and set `additionalProperties: false` everywhere. It cannot be combined with streaming or tools.
- **Gemini:** pass the Pydantic `model_json_schema()` with JSON MIME type. Gemini ignores unsupported schema keywords, and you must still validate.
- **Both:** wrap the call with Pydantic validation and one repair retry, then fall back to the other provider.

### Cited Findings — Groq
- **Strict json_schema models** (`strict: true`, constrained decoding): `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `meta-models/muse-spark-open`. Best-effort (`strict: false`, the default) also includes `openai/gpt-oss-safeguard-20b`. "Other models can use JSON Object Mode, which doesn't enforce your schema." — [Groq structured outputs](https://console.groq.com/docs/structured-outputs) (retrieved 2026-12-04)
- **Strict-mode schema rules:** "All properties must be listed in `required`". Optional fields are written as nullable types (`["string","null"]`). "Every object must set `additionalProperties: false`". Supported: string, number, boolean, integer, object, array, enum, `anyOf`, `$defs`/`$ref`, recursion. — [Groq structured outputs](https://console.groq.com/docs/structured-outputs)
- **JSON Object Mode** (`{"type":"json_object"}`) guarantees valid JSON syntax, not schema adherence. The prompt must explicitly ask for JSON. It is available on all models. — [Groq structured outputs](https://console.groq.com/docs/structured-outputs)
- "Streaming and tool use are not currently supported with Structured Outputs." — [Groq structured outputs](https://console.groq.com/docs/structured-outputs)
- **Groq doc example pattern:** pass `Model.model_json_schema()` as the schema, then `Model.model_validate(json.loads(resp.choices[0].message.content))`. — [Groq structured outputs](https://console.groq.com/docs/structured-outputs)
- **Tool use:** "All models hosted on Groq support tool use".
  - Parallel tool use: **No** for `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `openai/gpt-oss-safeguard-20b`. **Yes** for `qwen/qwen3.8-27b`, `minimaxai/minimax-m2.7`, `meta-models/muse-spark-open`, `llama-3.3-70b-versatile`, `llama-3.1-8b-instant`.
  - Built-in tools (browser search, code execution) run server-side only on the gpt-oss 20b/120b models.
  - Remote MCP is also supported. Local tools mean you manage the loop over multiple API calls. — [Groq tool use](https://console.groq.com/docs/tool-use) (retrieved 2026-12-05)

### Cited Findings — Gemini
- **Gemini docs pattern** for Pydantic structured output:
  ```python
  client.models.generate_content(
      model=...,
      contents=prompt,
      config={"response_format": {"text": {"mime_type": "application/json",
                                           "schema": Recipe.model_json_schema()}}},
  )
  ```
  followed by `Recipe.model_validate_json(response.text)`. The example uses `model="gemini-3.5-flash"`. — [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- **Supported JSON Schema features:**
  - types string/number/integer/boolean/object/array/null (nullable via a type array)
  - `title`, `description`, `properties`, `required`, `additionalProperties`
  - string `enum` and `format` (date-time, date, time)
  - number `enum`, `minimum`, `maximum`
  - array `items`, `prefixItems`, `minItems`, `maxItems`
  
  Output follows schema key order. "Unsupported schema properties are ignored". Very large or deeply nested schemas may be rejected. — [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- **Structured output + tools together** is supported "only for Gemini 3 series models in preview (`gemini-3.1-pro-preview` and `gemini-3.5-flash`)" according to the structured-output page. — [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output). Caveat: this page's retrieval date is unknown, and `gemini-3.5-flash` is now auto-routed to `gemini-3.6-flash` per the [deprecations page](https://ai.google.dev/gemini-api/docs/deprecations). The page may be stale.
- **Function calling modes:** AUTO (default; "Model decides whether to call a function or respond directly"), ANY (must call a function), NONE, VALIDATED ("ensures function schema adherence"). They are set via `tool_choice` in `generation_config`, and `allowed_tools` restricts which functions can be called. Parallel and compositional (chained) function calling are supported. — [Gemini function calling](https://ai.google.dev/gemini-api/docs/function-calling) (retrieved 2026-11-02; page truncated)
- **Gemini 3 thought signatures:** "The SDKs automatically handle thought signatures for you". If you manage history yourself in stateless mode (`store=False`), you must return the model's steps "exactly as received", including `thought` and `function_call` steps. — [Gemini function calling](https://ai.google.dev/gemini-api/docs/function-calling)

### Inferences
- **The Gemini docs now show a newer request shape** (`response_format`/`generation_config`/`tool_choice`, and an "Interactions API" — see Q6). Older `google-genai` code used `config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=MyModel)` and `response.parsed`. Which shape works depends on the installed SDK version. **Pin the `google-genai` version and test the call in the first 15 minutes.** This is unverified this session; the fetched page did not document `response_schema`/`response.parsed`.
- **One Pydantic schema should work for both providers.** Use `model_config = ConfigDict(extra="forbid")`, no defaults (every field required), optionals as `X | None`, and `Literal[...]` enums for intent and unit. Groq strict needs `additionalProperties:false` plus all-required; Gemini accepts `required`/`additionalProperties`. Keep nesting to 2 levels to avoid Gemini's "deeply nested" rejection. Inspect `model_json_schema()` output once: Pydantic emits `anyOf` with null for optionals and `$defs` for nested models. Groq supports both; for Gemini, `$defs` support was not confirmed on the page fetched.
- **Validation/repair loop:**
  1. Call provider A with strict schema.
  2. If HTTP error, timeout (>4 s) or `ValidationError`, retry once on the same provider with the validation error text appended ("Your previous output failed: ...; return corrected JSON").
  3. Then call provider B.
  4. If everything fails, send a template reply: "Maaf kijiye, dobara bhej dein?" ("Sorry, could you send it again?").
  
  Then run **semantic validation in code**: SKU exists, qty > 0, unit allowed for the SKU. This is separate from schema validation.
- **Parallel tool calls are irrelevant** to the recommended design, because no tool loop is used. If the team does use tools, note that gpt-oss on Groq does not do parallel tool calls.

### Gaps
- No `tool_choice` / `parallel_tool_calls` / strict-tools parameter details for Groq (not in the tool-use page; they are in the API reference, which was not fetched).
- No published reliability or accuracy numbers for structured extraction on either provider.
- Whether Gemini's current schema mode accepts `$ref`/`$defs` and `anyOf` was not confirmed.

---

## Q4. Intent classification: single structured-output call returning intent + lines

### Takeaway
Use **one extraction call per inbound message** that returns `intent` (enum), `lines[]`, `edits[]`, `answer_to_pending` and `language`, with conversation state and the pending question in the prompt. This halves latency and rate-limit usage compared with separate classify and extract calls. Code then routes on the intent. This is Anthropic's routing pattern, with the classifier and the extractor fused.

### Cited Findings
- "Routing classifies an input and directs it to a specialized followup task." — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- Gemini schema enums are supported for strings (`enum`). — [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- Groq strict mode supports `enum` and `anyOf`. — [Groq structured outputs](https://console.groq.com/docs/structured-outputs)

### Inferences (proposed schema)
```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["new_order","add_items","edit_order","repeat_usual","confirm_yes","confirm_no",
                 "choose_option","accept_substitute","reject_substitute","change_delivery",
                 "complaint","price_dispute","question","greeting","out_of_scope"]
Unit = Literal["kg","g","litre","ml","dozen","piece","packet","bag","carton","unknown"]

class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_text: str            # as written by customer, e.g. "chawal"
    item_guess: str | None    # normalized English, e.g. "rice"
    quantity: float | None
    unit: Unit
    brand: str | None
    confidence: float         # 0..1

class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: Literal["remove","set_quantity","add","change_delivery"]
    target: str | None        # "eggs", "rice"
    quantity: float | None
    unit: Unit | None
    delivery_when: str | None # "tomorrow"

class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent
    lines: list[Line]
    edits: list[Edit]
    selected_option_index: int | None   # answer to pending question
    language: Literal["urdu","roman_urdu","english","mixed"]
    needs_owner: bool
```
- Put `confidence` on intent as well if desired. If the intent confidence is low, ask a single disambiguation question instead of acting.
- **Interpreting "haan" and similar:** pass the current FSM state + head pending question + last bot message into the prompt. The model then only needs to map the reply to `confirm_yes` / `choose_option` / etc. Code decides what that means.

### Gaps
- No benchmark found comparing fused vs separate classifier/extractor accuracy on Urdu/Roman Urdu.

---

## Q5. Model choice, latency, free-tier limits, avoiding limits in a live demo, fallback

### Takeaway
- **Groq:** `openai/gpt-oss-20b` (~1000 tok/s, strict JSON schema) as the fast extractor. `openai/gpt-oss-120b` (~500 tok/s, strict) for harder messages or fallback.
- **Gemini:** `gemini-3.5-flash-lite` or `gemini-3.8-flash` (both Stable; Google recommends them for new projects) as the cross-provider fallback and/or phraser.
- **The binding free-tier constraint on Groq is 8K TPM per model** (30 RPM, 1K RPD). A prompt carrying the whole catalog will exhaust it in a few messages. Keep prompts small (retrieve candidate SKUs, don't paste the catalog) and spread calls across models and providers.
- **Llama 3.3 70B, Llama 4, Kimi K2 and Qwen3-32B should not be used:** they are deprecated or shut down on Groq (with a conflict on Llama 3.3, see below).

### Cited Findings — Groq models
- **Production models** (speed tok/s · context · max completion):
  - `llama-3.1-8b-instant` (560 · 131,072 · 131,072)
  - `llama-3.3-70b-versatile` (280 · 131,072 · 32,768)
  - `openai/gpt-oss-120b` (500 · 131,072 · 65,536)
  - `openai/gpt-oss-20b` (1000 · 131,072 · 65,536)
  - `whisper-large-v3`, `whisper-large-v3-turbo` (100 MB max file)
  
  — [Groq models](https://console.groq.com/docs/models) (retrieved 2026-12-04)
- **Preview models** ("may be discontinued at short notice"):
  - `qwen/qwen3.8-27b` (450 tok/s, 131K ctx, 16,384 max out)
  - `meta-models/muse-spark-open` (350 tok/s)
  - `minimaxai/minimax-m2.7` (260 tok/s, 196,608 ctx)
  - `openai/gpt-oss-safeguard-20b`
  - Orpheus TTS (`canopylabs/orpheus-v1-english`, `canopylabs/orpheus-arabic-saudi`)
  - prompt-guard models
  
  — [Groq models](https://console.groq.com/docs/models)
- **Deprecations (shutdown date → replacement):**
  - `llama-3.3-70b-versatile` 08/16/26 → `openai/gpt-oss-120b` or `qwen/qwen3.6-27b`
  - `llama-3.1-8b-instant` 08/16/26 → `openai/gpt-oss-20b`
  - `qwen/qwen3-32b` 07/17/26 → gpt-oss-120b
  - `meta-llama/llama-4-scout-17b-16e-instruct` 07/17/26
  - `meta-llama/llama-4-maverick-17b-128e-instruct` 03/09/26
  - `moonshotai/kimi-k2-instruct-0905` 04/15/26 → gpt-oss-120b
  - `qwen/qwen3.6-27b` 09/14/26 → `qwen/qwen3.8-27b`
  - `groq/compound`, `groq/compound-mini` 09/21/26
  
  Requests to deprecated IDs "will return errors after the shutdown date". — [Groq deprecations](https://console.groq.com/docs/deprecations)
  - **Conflict:** the models page still lists `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` as production. The deprecations page says they shut down 08/16/2026, and the rate-limits table does not list them. The July 2026 deprecation note says it "applies to free and developer-tier usage; enterprise customers with a committed-spend contract are not affected". Treat both Llama models as unavailable on free/dev tier and test before relying on them.
- **Groq rate limits** (the page says these are base limits; check console.groq.com/settings/limits for your org):
  - `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`: 30 RPM / 1K RPD / 8K TPM / 200K TPD each
  - `openai/gpt-oss-safeguard-20b`: 3 RPM / 2K TPM
  - Whisper large-v3 / turbo: 20 RPM / 2K RPD
  
  — [Groq rate limits](https://console.groq.com/docs/rate-limits) (retrieved 2026-12-04; the fetch noted the table may mix free and Developer plan values)
- **Groq rate-limit headers:**
  - `x-ratelimit-limit-requests` / `-remaining-requests` / `-reset-requests` (RPD)
  - `x-ratelimit-limit-tokens` / `-remaining-tokens` / `-reset-tokens` (TPM)
  - `retry-after` only on HTTP 429
  
  — [Groq rate limits](https://console.groq.com/docs/rate-limits)

### Cited Findings — Gemini models
- **Stable Flash-family endpoints:** `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`.
  - Preview: `gemini-3-flash-preview`, `gemini-3.1-pro-preview`.
  - Legacy access: `gemini-2.5-flash`, `gemini-2.5-flash-lite` ("not deprecated and will continue to be served until further notice").
  - Shut down: `gemini-2.0-flash`, `gemini-2.0-flash-lite`, `gemini-3.1-flash-lite-preview`.
  - Also listed: `gemini-4-argon` (Stable, 1M context).
  
  — [Gemini models](https://ai.google.dev/gemini-api/docs/models) (retrieved 2026-11-02)
- **Release and shutdown dates:**
  - `gemini-3.8-flash` released 2026-09-02, no shutdown announced
  - `gemini-3.7-flash` → auto-routed to 3.8-flash
  - `gemini-3.5-flash` → auto-routed to `gemini-3.6-flash`
  - `gemini-3.5-flash-lite` released 2026-07-21
  - `gemini-3.1-flash-lite` shutdown 2027-05-07 → `gemini-3.5-flash-lite`
  
  Google "recommends 3.5 Flash-Lite or 3.8 Flash for new projects". — [Gemini deprecations](https://ai.google.dev/gemini-api/docs/deprecations)
  - **Conflict:** a third-party blog (Oct 2026) claims Gemini 2.5 models were scheduled to shut down 2026-10-16 — [neuraplus blog](https://neuraplus-ai.github.io/blog/gemini-api-free-tier.html). The official page (retrieved 2026-11-02) says no shutdown date and "Legacy access". Avoid 2.5 regardless.
- **Gemini rate limits:** "applied per project, not per API key". Daily quotas "reset at midnight Pacific time". Per-model free-tier RPM/TPM/RPD are no longer printed in the docs: "can be viewed in Google AI Studio" (https://aistudio.google.com/rate-limit). Tier 1 requires linking billing. "Specified rate limits are not guaranteed". — [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) (retrieved 2026-11-02)
- The third-party blog says "Google no longer prints a fixed limits table". It mentions unverified figures of 15 RPM / 1,500 RPD for Flash in some tables and 5–15 RPM / 100–1,000 RPD in others. — [neuraplus blog](https://neuraplus-ai.github.io/blog/gemini-api-free-tier.html) (unverified, low reliability)
- **Gemini free tier and pricing:** free tier available for `gemini-3.5-flash`, `gemini-3.1-flash-lite` and `gemini-2.5-flash`. Free-tier content is "Used to improve our products" (paid: No). Paid prices per 1M input/output tokens:
  - gemini-3.5-flash: $1.50 / $9.00
  - gemini-3.1-flash-lite: $0.25 / $1.50
  - gemini-2.5-flash: $0.30 / $2.50
  
  — [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) (retrieval date unknown; it did not list 3.8-flash / 3.6-flash / 3.5-flash-lite, so it may be stale)

### Inferences
- **Suggested assignment:**
  - **Extraction:** Groq `openai/gpt-oss-20b` with strict json_schema (fastest, schema-guaranteed). Escalate to `openai/gpt-oss-120b` on validation failure or low confidence. Fall back to Gemini `gemini-3.5-flash-lite` (or `gemini-3.8-flash`) with the JSON schema.
  - **Phrasing bilingual replies:** templates for everything money-related (invoice, price difference, confirmation). Optionally use Gemini Flash-Lite, or Groq gpt-oss-20b in plain text mode, for friendly wording, and use a template on any failure. Gemini is likely stronger at Urdu script, but this is not verified; test both.
  - **Voice notes** (if in scope): Groq `whisper-large-v3-turbo` (20 RPM free).
- **gpt-oss reasoning tokens:** gpt-oss models are reasoning models, so reasoning tokens count toward TPM and latency. Look for a low reasoning-effort parameter in the Groq API reference to keep extraction fast and TPM-cheap. Not verified this session.
- **TPM budget math (Groq free, 8K TPM per model):** a 1,500-token prompt plus a 300-token output is about 1.8K tokens, so roughly 4 messages per minute per model. That is fine for a judged demo but tight if judges spam messages. Mitigations:
  - (a) compact system prompt (<800 tokens) plus only the top-k candidate SKUs (5–10 lines) instead of the full catalog
  - (b) round-robin gpt-oss-20b → gpt-oss-120b → qwen3.8-27b. Each has its own per-model limit per the table, but qwen is preview.
  - (c) Gemini as overflow
  - (d) read `x-ratelimit-remaining-tokens` from each response and pre-emptively switch provider when it is below ~2K
  - (e) cache extraction results by message hash, so replayed demo messages cost nothing
  - (f) consider a paid/Dev tier key or Gemini Tier 1 (billing linked) for demo day
- **Gemini free tier:** check the AI Studio rate-limit page for the exact project's numbers before the demo. Limits are per project, so separate keys in the same project do not add quota.
- **Circuit breaker:** keep `{provider: {fail_count, open_until}}` in memory. After 2 consecutive failures or a 429, open the circuit for `retry-after` seconds (Groq) or 30–60 s (Gemini) and route to the other provider. Set per-call timeouts around 5 s.

### Gaps
- No official latency (time-to-first-token) numbers found for Gemini 3.x Flash/Flash-Lite. Groq publishes throughput (tok/s) only.
- Gemini per-model free-tier RPM/TPM/RPD figures are not published in the docs (AI Studio only).
- It is unclear whether Groq's rate-limit table is free-tier or Developer-tier values.
- No Urdu/Roman-Urdu quality comparison between gpt-oss and Gemini Flash was found.

---

## Q6. Reading exact token usage from each SDK for the trace log

### Takeaway
- **Groq** (OpenAI-compatible): read `resp.usage`, i.e. `prompt_tokens`, `completion_tokens`, `total_tokens`, plus timing fields. Also log the `x-ratelimit-remaining-*` headers.
- **Gemini:** depends on the API surface. The current docs show the **Interactions API** with `interaction.usage.total_input_tokens / total_output_tokens / total_thought_tokens / total_cached_tokens / total_tool_use_tokens / total_tokens`. Classic `generate_content` returns `response.usage_metadata` (field names not verified this session).

### Cited Findings
- **Gemini tokens page (Interactions API):** usage fields `total_input_tokens`, `total_output_tokens`, `total_thought_tokens`, `total_cached_tokens`, `total_tool_use_tokens`, `total_tokens`, read as `interaction.usage.total_input_tokens` etc. `client.models.count_tokens(...)` counts input only. — [Gemini token counting](https://ai.google.dev/gemini-api/docs/tokens) (retrieved 2026-11-02; the page did not document `generate_content`'s `usage_metadata`)
- Groq rate-limit headers (above) give remaining TPM/RPD on every response. — [Groq rate limits](https://console.groq.com/docs/rate-limits)

### Inferences
- From prior SDK knowledge, not verified this session:
  - **`google-genai` `generate_content`:** `response.usage_metadata.prompt_token_count`, `.candidates_token_count`, `.thoughts_token_count`, `.cached_content_token_count`, `.total_token_count`.
  - **Groq:** `completion.usage.prompt_tokens`, `.completion_tokens`, `.total_tokens`, and timing fields `queue_time`, `prompt_time`, `completion_time`, `total_time`.
  
  The team should print the raw usage object once and adapt.
- **Trace table schema (SQLite):** `trace(id, msg_id, customer, step, provider, model, latency_ms, input_tokens, output_tokens, thought_tokens, request_json, response_json, validation_ok, risk_flags, state_before, state_after, created_at)`. The React dashboard just lists rows grouped by `msg_id`. Log **every pipeline step**, including deterministic ones (catalog match, stock check, pricing, risk rules) with `provider="code"`, so judges see "code for math" in the trace.
- Tracing frameworks (Logfire/OTel through PydanticAI) are optional. A custom SQLite trace is easier to show and explain.

### Gaps
- `usage_metadata` field names for current `google-genai` `generate_content`, and Groq `usage` timing fields, were not verified on an official page this session.

---

## Q7. Prompt design for Urdu / Roman Urdu extraction and bilingual replies; catalog in context vs retrieval

### Takeaway
Keep the extraction prompt short and few-shot, with 4–6 Roman Urdu/Urdu/English examples covering units, "same as last time", edits and confirmations. Map item text to SKUs in **code** (synonym table plus fuzzy match), passing only top-k candidates or an alias list to the LLM, not the full catalog. Generate replies from templates in the customer's detected language, with the LLM used optionally for tone.

### Cited Findings
- Prompt chaining makes "each LLM call an easier task". — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents)
- Gemini uses schema `title`/`description` "to guide the model", and output follows schema key order. — [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- Groq free-tier TPM is 8K per model for gpt-oss/qwen. — [Groq rate limits](https://console.groq.com/docs/rate-limits)

### Inferences
- **Use `Field(description=...)` in the Pydantic schema** to carry extraction rules: e.g. `quantity`: "number only; 'aadha' = 0.5, 'paav' = 0.25 kg, 'darjan' = dozen". Both providers see descriptions in the schema, which keeps the system prompt short.
- **Prompt skeleton:**
  - **System** (≤600 tokens): role, rules ("never invent prices, never guess brand, set null when unsure, confidence <0.7 if ambiguous"), unit glossary (kilo/kg, paav, darjan, packet, bori/bag, litre), intent definitions.
  - **Context block:** current order state, current lines (compact), pending question + options, last bot message, and the customer's "usual" order (only when the message contains usual / pichli dafa / same as last time; detect that with a regex first).
  - **Few-shot:** 4–6 compact input→JSON pairs.
  - **User:** the raw message.
- **Catalog handling:** a Pakistani kiryana catalog of a few hundred SKUs would blow the 8K TPM budget. Instead:
  - (1) normalize text and look up a synonym dict in code (chawal/chaawal/rice → rice family, anday→eggs, cheeni→sugar, ghee/tel)
  - (2) rapidfuzz against SKU names and aliases
  - (3) if several SKUs match with different prices → create a pending question listing them with prices (code-generated)
  - (4) only if no match, ask the LLM to pick from top-k (k ≤ 10).
- **Bilingual replies:** respond in the detected `language` field. Use Roman Urdu templates by default (most common on Pakistani WhatsApp) with English item names and PKR amounts formatted by code (`Rs 1,250`). Optional LLM rephrase must keep all numbers verbatim (number-check guard described in Q2).

### Gaps
- No sources were found on LLM accuracy for Roman Urdu extraction, or on any Urdu unit glossary standard. Few-shot examples need to be authored by the team.

---

## Q8. Idempotency/concurrency (exactly-once processing, per-customer ordering) and async FastAPI integration

### Takeaway
Acknowledge the webhook immediately (HTTP 200) and process asynchronously. De-duplicate on the provider's message ID with a unique DB constraint. Serialize processing per customer with an in-process `asyncio.Lock` keyed by phone number, or a per-customer `asyncio.Queue` worker. For a single-process hackathon deployment, that is enough. No Celery or Redis needed.

### Cited Findings
- No primary sources were fetched for this question this session (tool-call budget). See Gaps.

### Inferences (standard patterns; verify against WhatsApp provider docs used by the team)
- **Pattern:**
  ```python
  locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

  @app.post("/webhook")
  async def webhook(payload: dict, bg: BackgroundTasks):
      for msg in parse(payload):
          # INSERT OR IGNORE into inbound(msg_id PRIMARY KEY, phone, body, received_at)
          if db.insert_inbound_if_new(msg):      # False if duplicate delivery
              bg.add_task(handle, msg)
      return {"ok": True}                         # respond fast

  async def handle(msg):
      async with locks[msg.phone]:                # per-customer ordering
          await process_message(msg)              # extract → validate → FSM → reply → trace
  ```
- **Exactly-once:** "at-least-once delivery + idempotent consumer".
  - The `msg_id` primary key prevents double processing on webhook retries.
  - Mark `processed_at` after the reply is sent. On startup, re-enqueue rows with `processed_at IS NULL`.
  - Make outbound sends idempotent by storing `reply_for_msg_id`.
- **Order of arrival:** messages may arrive out of order. Sort by provider timestamp inside the per-customer queue if needed.
- **Duplicate-order risk rule** (within 2 minutes): compare a hash of the normalized lines with the customer's orders from the last 120 s. This is distinct from webhook dedup.
- **Owner approve/correct queue:** an `owner_tasks` table with `{order_id, reason, risk_flags, proposed_action, status}`. The dashboard has one-tap approve/correct. Approval triggers the FSM transition and a templated customer message.
- **Use async SDK clients** (`groq.AsyncGroq`; `google-genai` has `client.aio.models.generate_content`) inside the FastAPI event loop, so LLM calls don't block other customers. The `client.aio` surface is from prior knowledge, not verified this session.
- **FastAPI `BackgroundTasks` limitation:** it runs in the same process after the response. If the process restarts, in-flight tasks are lost. That is acceptable for a hackathon, with the startup re-enqueue as the safety net.

### Gaps
- No official FastAPI, Meta WhatsApp Cloud API or Twilio docs were fetched this session to confirm webhook retry semantics, message-ID fields or response-time requirements. Another researcher or the team should verify these, e.g. that WhatsApp Cloud API expects a quick 200 and retries on failure.
- The async API surface of the current `google-genai` SDK (and whether the Interactions API changes it) was not verified.

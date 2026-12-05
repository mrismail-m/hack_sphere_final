# Customer memory, correction learning, fuzzy/semantic matching, unit parsing, and a deterministic stock/pricing/credit/order-versioning engine (Python kiryana WhatsApp agent)

Scope note: this covers the data and logic layer only (memory, matching, units, money/stock/ledger, versioning, dedup, data loading). Research used about 18 tool calls. Where a recommendation is my own engineering judgement and not taken from a source, it is under "Inferences" and has no citation.

## 1. Customer memory: relational store vs agent memory frameworks; building "the usual"

### Takeaway
For orders, balances, credit limits and brand history, a plain relational store (SQLite through SQLModel/SQLAlchemy, or plain `sqlite3`) is the right fit. Similarity-based memory frameworks (mem0, Zep and similar) are built for fuzzy conversational recall and are measurably less reliable for exact state and aggregation. "The usual" should be a deterministic SQL/pandas query over order lines, scored by frequency and recency.

### Cited Findings
- mem0's own guide defines unstructured memory as "a memory stored as natural language... with no predefined fields," retrieved by similarity. Structured memory is "a memory with a defined shape, specific fields with specific types," which supports exact filtering and aggregation. It recommends structured memory for "filters, reporting, and anything downstream code reads directly" — [mem0 blog: structured vs unstructured memory](https://mem0.ai/blog/structured-vs-unstructured-memory-in-ai-agents-explained)
- The same mem0 page reports that in its own blocker test the unstructured (LLM-inferred) memory was stored in only 2 of 12 trials, while the structured version written with `infer=False` was stored every time. It also says metadata filters match only top-level keys, and nested fields (e.g. a nested `amount`) cannot be filtered — [mem0 blog](https://mem0.ai/blog/structured-vs-unstructured-memory-in-ai-agents-explained)
- A 2026 arXiv paper argues that unstructured recall memory (Mem0, Zep and others) is unreliable for "exact facts, current state, aggregation, relations, or explicit unknowns." Its reasons: similarity finds text *about* a topic rather than the fact itself, compression is lossy, absence is hard to prove, and errors compound — [arXiv 2604.27906, "From Unstructured Recall to Schema-Grounded Memory"](https://arxiv.org/pdf/2604.27906)
- That paper's own benchmarks on a Splitwise-style app (closest to a credit/balance ledger) gave these accuracies: their system 95.2%, Supermemory 73.75%, Cognee 68.0%, Mem0 graph 59.1%, Mem0 no-graph 54.9%, Zep 25.7%. On an end-to-end memory benchmark, third-party systems scored 80–87% F1. **Caveat:** the authors sell a competing product (xmemory). They admit the benchmarks are deliberately structured, that vendors could tune their systems better, and that unstructured retrieval "remains useful for thematic recall and exploratory search" — [arXiv 2604.27906](https://arxiv.org/pdf/2604.27906)
- The paper recommends storing memory as "addressable, versioned facts with provenance," using explicit nulls for unknowns, and treating reads as "constrained queries over verified records," which makes results deterministic and auditable — [arXiv 2604.27906](https://arxiv.org/pdf/2604.27906)

### Inferences
- **Recommendation:** use SQLite (one file, part of the Python stdlib, nothing to install on Windows) with SQLModel or plain SQLAlchemy. Postgres adds setup with no benefit in a 3-hour build. Suggested minimal schema:
  - `products(sku PK, name, aliases_json, category, unit_base, pack_size, price_paisa, bulk_min_qty, bulk_price_paisa, stock_qty, effective_date)` loaded from the judges' file.
  - `customers(id PK, phone UNIQUE, name, credit_limit_paisa, balance_paisa)`.
  - `orders(id PK, customer_id, status, current_version, created_at, content_hash)`.
  - `order_versions(order_id, version, created_at, reason, total_paisa, PRIMARY KEY(order_id, version))`, immutable.
  - `order_lines(order_id, version, line_no, sku, qty_base, unit_price_paisa, line_total_paisa, pricing_rule)`, immutable per version.
  - `aliases(alias_norm, sku, customer_id NULL, source['catalog'|'owner'|'auto'], weight, hits, created_at)`, covering both global and per-customer aliases.
  - `ledger_entries(id, txn_id, account, direction, amount_paisa, order_id, version, created_at)`, append-only.
  - `stock_moves(id, sku, delta_qty, reason, order_id, version, created_at)`, append-only.
  - `processed_messages(wa_message_id PK, received_at)`.
- **"Usual items" scoring.** For each (customer, sku): `score = Σ_orders exp(-λ·days_since_order)` (recency-weighted frequency, half-life about 30 days, so λ = ln2/30). Brand preference within a category is `score(sku) / Σ score(category)`. The "usual basket" is the SKUs with score above a threshold, or appearing in ≥50% of the last N orders, with quantity set to the median of past quantities. "Same as last time" should simply return the lines of the most recent *delivered/confirmed* order version. It needs no scoring. The bot always confirms with the exact text ("Last time: 2 kg Super Kernel rice, 1 Olper's milk. Same?").
- The LLM's job is only to classify intent (`repeat_last`, `usual`, `new_items`) and pull out product mentions. The SQL layer decides the actual items, so wrong memory recall cannot happen.
- A memory framework would only be worth adding for free-form, unstructured preferences ("deliver after Asr", "don't send loose sugar"). Even those fit in a `customer_notes` text column at hackathon scale. mem0, Zep/Graphiti, LangMem or Letta would add dependencies, LLM calls and non-determinism, which judges may penalize.

### Gaps
- I did not fetch current mem0/Zep/LangMem/Letta docs on pricing or offline use. The comparison numbers come from one vendor-authored paper and have not been independently replicated.

## 2. Learning from owner corrections

### Takeaway
I found no specific source on correction-table patterns. The standard approach is a scored alias/correction table, with global and per-customer rows, read at match time as a strong ranking signal. It can also supply few-shot examples for the LLM. To show that learning happened, replay the same message before and after the correction.

### Cited Findings
- Storing structured facts deliberately (mem0's `infer=False` path) was reliable in 12/12 trials, against 2/12 for LLM-inferred storage. This supports writing corrections directly to a table instead of hoping an LLM memory layer picks them up — [mem0 blog](https://mem0.ai/blog/structured-vs-unstructured-memory-in-ai-agents-explained)
- Schema-grounded memory recommends "versioned facts with provenance," which here means recording who corrected what, when, and for which customer — [arXiv 2604.27906](https://arxiv.org/pdf/2604.27906)

### Inferences
- **Pattern:** when the owner corrects ("Ali ka doodh = Tarang 1L, not Olper's"), insert or update `aliases(alias_norm='doodh', sku='TARANG-1L', customer_id=ali, source='owner', weight=+1)`. When the owner rejects a match, write a negative-weight row for (alias, wrong_sku). Repeated confirmations increase `hits`.
- Scope precedence: per-customer owner correction > global owner correction > catalog alias > fuzzy/semantic. Suggested score bonus: `+0.5` per-customer and `+0.3` global, times `min(1, hits/3)`. Any negative correction removes that SKU from the candidates for that alias and scope.
- **Promotion rule:** if the same global correction is made for at least 2 different customers, promote it to global automatically (`source='auto'`).
- **Few-shot injection:** pull the last k (5–10) owner corrections relevant to the tokens in the message and put them in the extraction prompt as `input → sku` examples. This also covers phrasings the deterministic layer misses. The deterministic table remains the source of truth.
- **Showing it measurably in the demo:** (1) a "Learned from owner" badge in the confirmation text; (2) a small eval CSV of about 30 messages with expected SKUs, reporting top-1 accuracy before and after replaying corrections; (3) a counter in an owner dashboard showing how many ambiguity questions were avoided thanks to corrections.

### Gaps
- No primary source found on alias-correction feedback loops in grocery search. These patterns are standard practice but uncited here.

## 3. Fuzzy matching and Roman Urdu spelling variation

### Takeaway
Use RapidFuzz with an explicit processor, since processing is NOT on by default in v3. Run it after a custom Roman Urdu normalizer: lowercase, collapse repeated letters, map vowel and consonant variants, then do a phonetic key. Roman Urdu has no standard spelling. The UrduPhone + Lex-Var research line gives the idea, but I found no maintained pip library for it.

### Cited Findings
- RapidFuzz scorers return 0–100. `ratio` is normalized Indel similarity. `partial_ratio` finds the best-aligned substring of the shorter string (optimal for needles ≤64 chars). `token_sort_ratio` sorts the words first. `token_set_ratio` returns 100 when one string's words are a subset of the other's and drops only on real conflicts (e.g. "dog" vs "cat" = 92.31). `token_ratio` is the max of set and sort. `WRatio` is a weighted combination. Scores below `score_cutoff` come back as 0 — [RapidFuzz fuzz docs](https://rapidfuzz.github.io/RapidFuzz/Usage/fuzz.html)
- `process.extract`/`extractOne` default to scorer `WRatio` and **processor None** (no lowercasing or punctuation stripping unless you pass `processor=utils.default_process`). `extract` defaults to `limit=5`. With dict choices the result tuple holds the dict key. `cdist` defaults to `ratio` and supports `workers=-1` — [RapidFuzz process docs](https://rapidfuzz.github.io/RapidFuzz/Usage/process.html)
- Roman Urdu "lacks standard spelling." Khan & Karim's clustering framework for lexical normalization combines **UrduPhone** (a phonetic encoding of Roman Urdu), a character-level string-matching component, a feature-based similarity function, and the **Lex-Var** clustering algorithm — [arXiv 2004.00088 / Natural Language Engineering](https://arxiv.org/abs/2004.00088)

### Inferences
- **Normalizer (custom, about 30 lines):** lowercase → strip punctuation → collapse runs of the same letter (`chaawal→chawal`, `anday`/`andey` handled by the next step) → map common variants (`ee→i`, `oo→u`, `aa→a`, `ey/ay/e$→e`, `w↔v`, `q→k`, `kh→k` only for the phonetic key, `z/dh` merge) → drop trailing plural/oblique endings (`-on`, `-ein`). Store both the plain normalized form and a phonetic key, and index catalog aliases under both. Example: `cheeni`/`chini`/`cheenee` → `chini`; `anday`/`ande`/`andey`/`anda` → `ande`/`and`.
- **Scorer choice:** for short product queries against short names or aliases, use `max(token_set_ratio, partial_ratio)` on normalized strings, or `WRatio` with `processor=utils.default_process`. `token_set_ratio` handles "olpers doodh 1 litre" vs "Olper's Milk 1L". It is generous to subsets, so a bare "rice" query scores 100 against every rice SKU. That is good for building the candidate set and bad for picking one item. Suggested thresholds (tune on the eval CSV): ≥90 counts as a strong match; 75–90 is a candidate; <75 is not a match unless the phonetic key matches exactly.
- **Urdu script input:** keep a small hand-made Urdu→Roman/SKU alias dictionary (دودھ→doodh, چاول→chawal, انڈے→anday, چینی→cheeni, آٹا→atta, گھی→ghee). Better still, ask Gemini/Groq in the extraction prompt to output each item both as written and transliterated. With tens to hundreds of SKUs, a full transliteration library is unnecessary.
- **Brand misspellings** (Olpers/Olper's/Olpur, Tarang/Taraang) are well handled by RapidFuzz plus aliases from the catalog file. Brands are the strongest use of fuzzy matching.

### Gaps
- I found no maintained pip package for Roman Urdu normalization or UrduPhone. I did not get the paper's full results or code-release status (the abstract page did not include them).
- I did not verify a Python Urdu↔Roman transliteration library.

## 4. Semantic matching: embeddings vs LLM candidate selection; vector store

### Takeaway
For tens to hundreds of SKUs, embeddings are optional. Exact alias match, the normalizer, RapidFuzz, and an LLM that picks from a short, explicit candidate list cover most cases. If embeddings are used, `gemini-embedding-001` through the API (free tier) is the lightest option for a Windows laptop with no GPU. Hold the vectors in a numpy array in memory. Chroma and sqlite-vec are overkill at this scale.

### Cited Findings
- `gemini-embedding-001` is the stable Gemini API embedding model. It takes up to 2,048 input tokens, outputs 128–3072 dimensions (768/1536/3072 recommended), is free on the free tier and $0.15 per 1M input tokens on the paid tier ($0.075 batch), and was last updated June 2025. The page mentions no newer successor — [Google AI Studio model page](https://aistudio.google.com/docs/models/gemini-embedding-001); GA announcement: [Google Developers Blog](https://developers.googleblog.com/en/gemini-embedding-available-gemini-api/)
- `paraphrase-multilingual-MiniLM-L12-v2` has about 0.1B parameters, 384-dim vectors, a 128-token max sequence and "50 languages." The fetched card text did not list them, so Urdu support was not confirmed — [HF model card](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
- `intfloat/multilingual-e5-small` has 0.1B parameters, 384-dim vectors, 512 max tokens, and covers about 100 languages inherited from XLM-RoBERTa. It **requires "query: "/"passage: " prefixes** (omitting them hurts quality). The card warns that "low-resource languages may see performance degradation" and that similarity scores cluster around 0.7–1.0, so only the ranking is meaningful, not absolute thresholds — [HF model card](https://huggingface.co/intfloat/multilingual-e5-small)
- `BAAI/bge-m3` produces 1024-dim vectors, handles 8192 tokens, supports 100+ languages, and does dense, sparse and multi-vector (ColBERT) retrieval. Urdu was not specifically mentioned on the fetched page — [HF model card](https://huggingface.co/BAAI/bge-m3)
- `sqlite-vec` is a "fast enough" pure-C SQLite vector extension (`pip install sqlite-vec`) that runs on Windows. It uses `vec0` virtual tables with `MATCH ... ORDER BY distance LIMIT k` KNN queries. It is **pre-v1, and breaking changes are expected** — [sqlite-vec GitHub](https://github.com/asg017/sqlite-vec)

### Inferences
- **Recommended:** precompute catalog embeddings (name + aliases + category, e.g. "Super Kernel Basmati chawal rice 1kg") at load time with `gemini-embedding-001` at 768 dims, `task_type` retrieval document/query. Store them as an `np.ndarray`. Cosine similarity is a single matrix-vector product, well under a millisecond for 500 SKUs. Re-embed when the catalog reloads, and cache by SKU+text hash so new judge files don't require re-embedding everything.
- **Offline fallback:** `multilingual-e5-small` through sentence-transformers runs on CPU (about 0.1B parameters, roughly a few hundred MB download). This pulls in PyTorch, a large install on Windows, so it is a risky install in a 3-hour window. LaBSE (about 470M params) and BGE-M3 (568M, XLM-R large) are heavier still. Avoid them on a GPU-less laptop for the hackathon. The BGE-M3 parameter count is from memory and not verified.
- **The LLM as the semantic layer:** a better option for category-level semantics ("chawal" → the rice category) is a category-alias map in the data (chawal/rice/basmati/sella → category RICE). The LLM's extraction step should output a `category_guess` plus `brand_guess`. Groq (fast) or Gemini Flash can then rerank a candidate list of ≤10 SKUs supplied by code, and must return a SKU from that list (validate it: reject any SKU not in the list). This handles anday→eggs and doodh→milk with no vector store.
- Embedding similarity on very short Roman Urdu words is noisy. Treat it as one weighted signal, never as an automatic acceptance.

### Gaps
- I did not confirm whether Google has released a newer embedding model (e.g. a "gemini-embedding-2") by Dec 2026. The fetched page listed only `gemini-embedding-001` (page says last updated June 2025). Check ai.google.dev before building.
- I found no benchmark of these models on Roman Urdu grocery terms specifically. Explicit Urdu presence in the language lists was not confirmed from the fetched card text.

## 5. Hybrid ranking formula and the "ask only when price differs" rule

### Takeaway
Use a deterministic, weighted score in which exact alias and owner-correction hits dominate and customer history breaks ties. Ask the customer only when the top candidates differ in price (or pack size) by more than a set amount and no signal clearly separates them.

### Cited Findings
- `token_set_ratio` scores 100 whenever one string's tokens are a subset of the other's (so a generic "chawal" query ties across all rice SKUs). Fuzzy score alone cannot choose between them, and history or corrections must break the tie — [RapidFuzz fuzz docs](https://rapidfuzz.github.io/RapidFuzz/Usage/fuzz.html)
- E5 similarity scores cluster around 0.7–1.0, so embedding scores should be min-max normalized within the candidate set or rank-based, not thresholded absolutely — [multilingual-e5-small card](https://huggingface.co/intfloat/multilingual-e5-small)

### Inferences
- **Candidate generation:** the union of (a) exact alias hits (normalized and phonetic), (b) RapidFuzz top 10 with score ≥70, (c) the same category as the LLM's `category_guess`, and (d) embedding top 5.
- **Score (all components scaled 0–1):**
  `S = 1.0·exact_alias + 0.6·owner_corr_cust + 0.4·owner_corr_global + 0.35·fuzzy/100 + 0.25·emb_norm + 0.4·history_share + 0.1·in_stock − 1.0·negative_corr`
  Here `history_share` is the customer's recency-weighted share of purchases within that category (section 1). Keep the weights in a config file and tune them on the eval CSV.
- **Decision rule:**
  1. If the top candidate has an exact alias or owner correction, or `S1 − S2 ≥ 0.25`, auto-select it and state the choice in the confirmation ("Olper's 1L (your usual)").
  2. Otherwise, take candidates within 0.25 of the top. If they all have the same unit price and pack (e.g. the same product in identical packaging), pick the top one silently.
  3. If prices differ, by any amount or by more than a configurable `ASK_THRESHOLD_PAISA`, ask a numbered question listing the prices ("Chawal: 1) Super Kernel Basmati Rs 320/kg 2) Sella Rs 280/kg 3) Broken Rs 180/kg. Reply 1/2/3"). Put the customer's usual first.
- The confirmation always shows the chosen SKU and price. A wrong silent choice is cheap to correct and becomes an owner/customer correction (section 2).

### Gaps
- I found no published weighting scheme for hybrid grocery matching with purchase history. The weights above are starting values and need tuning.

## 6. Unit and quantity parsing

### Takeaway
Use a custom normalization table plus a small regex tokenizer. pint can represent kg/g/dozen conversions but cannot read Urdu fraction words. quantulum3 is English-oriented. Convert everything to an integer base unit per SKU (grams, ml or pieces) and detect conflicts against the SKU's sale unit.

### Cited Findings
- pint lets you define custom units at runtime with `ureg.define('name = definition = symbol = aliases')` or through definition files. Unit names can be Unicode but cannot contain whitespace, numbers or operators. Plurals are only automatic for "+s". Units defined at runtime are lost on exit unless kept in a definition file — [pint docs: defining units](https://pint.readthedocs.io/en/stable/advanced/defining.html)
- Python's `Decimal` accepts string input exactly (`Decimal('1.5')`), whereas floats carry binary error (`Decimal(3.14)` → `3.140000000000000124…`). Quantities such as 1.5 kg should therefore be parsed into `Decimal` or integer grams, never floats — [Python decimal docs](https://docs.python.org/3/library/decimal.html)

### Inferences
- **Fraction/multiplier words** (number words are applied to the following number or unit):
  - `aadha/adha` = 0.5
  - `paune/pone/pauna` = n − 0.25 (with no number: "pauna kilo" = 0.75)
  - `sawa` = n + 0.25 ("sawa kilo" = 1.25, "sawa do" = 2.25)
  - `dedh/dairh` = 1.5
  - `dhai/arhai/dhaai` = 2.5
  - `saadhe/sarhe` + n = n + 0.5 (n ≥ 3)
  - Number words: ek=1, do=2, teen=3, char=4, paanch=5, chay/chhe=6, saat=7, aath=8, nau=9, das=10, barah=12, bees=20.
- **Units:**
  - Weight: `kilo/kg/kilogram` = 1000 g; `gram/gm/g` = 1 g; `paao/pao/pav` = 250 g; `aadha kilo` = 500 g; `ser` ≈ 933 g traditionally. Many shops now treat ser loosely as about 1 kg, so make it a config value and confirm with the customer when used. `man/maund` = 40 ser, wholesale only.
  - Count: `darjan/dozen/darjen` = 12 pieces; `adha darjan` = 6.
  - Volume: `litre/liter/l` = 1000 ml; `adha litre` = 500 ml; `pao` of milk is sometimes used as 250 ml, so the meaning depends on the item.
  - Packs: `packet/pkt/peti/carton/dabba/bori(bag)` map to the SKU's `pack_size` from the catalog. `peti`/carton sizes must come from data.
- **Urdu-script digits:** Urdu uses Extended Arabic-Indic digits U+06F0–U+06F9 (۰–۹). Map them with `str.translate` to ASCII before regex (`str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')`). Python's `int()` also accepts Unicode decimal digits, but explicit translation keeps the regex simple. Also handle `½`, `1/2` and `1.5`.
- **Conflict detection:** each SKU has `sale_unit ∈ {weight, volume, piece, pack}`. Eggs sold per dozen versus per piece: "2 anday" = 2 pieces; "2 darjan anday" = 24 pieces. If the catalog only sells eggs by the dozen and the customer says "2 anday," ask ("2 single eggs or 2 dozen?"). Also ask for implausible quantities (e.g. "50 kg doodh," or a number with no unit for weight-sold goods, where it is unclear whether "2 chawal" means 2 kg or 2 bags). Missing units default to the customer's last-ordered unit for that SKU, stated in the confirmation.
- pint is unnecessary here. A dict of about 40 entries is easier to audit, has no dependency, and judges can read it. If the team wants pint for g↔kg↔ser, it would be custom units such as `paao = 250 * gram`. Names cannot contain spaces, so multi-word phrases still need custom handling.

### Gaps
- I did not fetch quantulum3 docs. Its Urdu support is assumed to be absent, which is unverified.
- The exact modern ser value in Pakistani retail (traditional ≈0.933 kg vs common 1 kg usage) is not sourced. Treat it as configurable.

## 7. Money, stock, credit and ledger engine

### Takeaway
Do all arithmetic in integer paisa, or `Decimal` built from strings, with an explicit rounding mode. Never use floats, and keep the LLM out of all calculations. Use append-only stock moves and ledger entries, with balances derived from them (or cached and recomputed). Corrections are new entries, never in-place edits. Check credit as `balance + order_total ≤ credit_limit` before confirming.

### Cited Findings
- Decimal represents decimal fractions exactly: `Decimal('0.1')*3 - Decimal('0.3') == 0`, while with floats the result is `5.55e-17`. The docs say decimal "is preferred in accounting applications which have strict equality invariants" — [Python decimal docs](https://docs.python.org/3/library/decimal.html)
- `quantize()` rounds to a fixed number of places. The default context rounding is `ROUND_HALF_EVEN` (banker's rounding), and `ROUND_HALF_UP` must be set explicitly (`Decimal('2.5').quantize(Decimal('1'), rounding=ROUND_HALF_UP)` → 3). Multiplication and division usually need a quantize afterwards — [Python decimal docs](https://docs.python.org/3/library/decimal.html)
- Modern Treasury's ledger design: model with **account, entry, transaction**. Balances are never edited directly, and changes are entries forming a complete log. Amount and direction are immutable, and only *pending* entries can be replaced (discarded with `discarded_at`, then excluded). Accounts have a debit-normal or credit-normal side, which avoids the ambiguity of signed numbers. Expose **posted / pending / available** balances, derived from summed debits and credits rather than stored — [Modern Treasury, How to Scale a Ledger Part II](https://moderntreasury.com/journal/how-to-scale-a-ledger-part-ii)
- Other ledger design write-ups found but not fetched: [freeCodeCamp: hidden bugs in how developers store money / double-entry in Go+Postgres](https://www.freecodecamp.org/news/build-a-bank-ledger-in-go-with-postgresql-using-the-double-entry-accounting-principle/), [Formance: How not to build a ledger](https://dev.to/formance/how-not-to-build-a-ledger-cfg), [Double-entry ledger design for software engineers](https://dev.to/borino88/double-entry-ledger-design-for-software-engineers-1hi2)

### Inferences
- **Money type:** integer paisa (`int`), with quantities as integer grams/ml/pieces. Then `line_total = qty_base * unit_price_per_base` can be computed exactly. For per-kg prices with gram quantities, `line_total_paisa = (qty_g * price_paisa_per_kg + 500) // 1000` (half-up). Alternatively use Decimal with `ROUND_HALF_UP` to the rupee. PKR retail bills are usually shown in whole rupees, so round each line to whole rupees half-up and state the rule on the invoice.
- **Bulk/tiered pricing:** the rule "10+ kg rice at Rs 300 instead of 320" applies to *all* units once the threshold is met. `unit_price = bulk_price if qty >= bulk_min else base_price`. Record `pricing_rule='bulk>=10kg'` on the line so the invoice can show "Bulk price applied (saved Rs 200)." For multiple tiers, store `bulk_rules` as a JSON list sorted by threshold and pick the highest threshold ≤ qty. Decide whether the threshold is per line or per SKU across lines, and put it in config. Per SKU across the order is fairer when edits split lines.
- **Daily price updates (effective dating):** store `prices(sku, price_paisa, bulk_json, effective_from)`. The current price is the row with the latest `effective_from ≤ now`. The confirmed order version **locks** `unit_price_paisa` on its lines. Edits re-price only changed or added lines at today's price, and the invoice notes it if the price changed since v1. This choice should be explicit, and it is a good point to show judges.
- **Stock lifecycle:** availability = `on_hand − reserved`. On confirmation, write `stock_moves(reason='reserve')`. On packing, either convert the reservation to a deduction or deduct at confirmation. For a hackathon, the simplest correct option is to deduct at confirmation and reverse on cancel or edit. An edit computes per-SKU `delta = new_qty − old_qty` and writes one stock move per changed SKU, checking `available ≥ delta` for increases. Wrap each confirmation or edit in a single SQLite transaction (`BEGIN IMMEDIATE`) so double-processing cannot oversell.
- **Out-of-stock substitution:** candidates are SKUs in the same category with available stock ≥ the requested quantity, ranked by the customer's history and then by price closeness. Message: `price_diff = sub.price − orig.price` gives "Tarang is Rs 20 cheaper" or "Rs 15 more." The number is computed in code, and the LLM only formats the template.
- **Credit check:** `if customer.balance_paisa + order_total_paisa > credit_limit_paisa:` block confirmation and offer options (reduce items, pay cash on delivery, or owner override). On an edit, check `balance − old_total + new_total`. Use these ledger accounts:
  - At confirmation (credit sale): debit `AR:customer` and credit `Sales`.
  - Cash payment: debit `Cash` and credit `AR:customer`.
  - Edit: either post reversal entries for v1 and new entries for v2, or (Modern Treasury style) keep entries *pending* until delivery and discard/replace them on edit. Posted balance = sum of entries.
- **Audit trail:** an `events` table (append-only JSON: who, what, when, the message id that caused it) gives judges a timeline view cheaply.

### Gaps
- I found no source specific to Pakistani retail invoice rounding conventions or GST on kiryana sales. Assume no tax unless the judges' data includes it.
- I did not fetch the integer-vs-Decimal discussion in the freeCodeCamp or Formance articles.

## 8. Order versioning, line diffs and the status state machine

### Takeaway
Treat every confirmed order state as an immutable version (v1, v2, …) holding a complete set of lines. Compute the diff by SKU between consecutive versions to drive the highlighted v2 invoice, stock deltas and ledger adjustments. Enforce status transitions with an explicit table, so edits after PACKED are rejected and the owner is warned.

### Cited Findings
- Ledger best practice is never to edit, only to append entries, with history kept audit-safe and discarded entries kept but excluded from balances. The same principle applies to order versions — [Modern Treasury Part II](https://moderntreasury.com/journal/how-to-scale-a-ledger-part-ii)
- Schema-grounded memory favours "addressable, versioned facts with provenance" — [arXiv 2604.27906](https://arxiv.org/pdf/2604.27906)

### Inferences
- **Diff algorithm:** `old = {sku: line}` and `new = {sku: line}`. Then `added = new − old`, `removed = old − new`, `changed = {s for s in old & new if qty or unit_price differs}`, `unchanged = rest`. Each diff row carries `old_qty, new_qty, old_total, new_total, delta`. Invoice v2 marks rows with ➕ added / ➖ removed / ✏️ changed, and on WhatsApp uses `*bold*` and `~strikethrough~` for old values. The footer shows `Old total → New total (± Rs X)`. Only changed SKUs are re-priced. Bulk thresholds must be rechecked for the SKU if the quantity crosses a threshold (e.g. 8 → 12 kg changes the unit price for all 12 kg). That is still "affected lines only."
- **State machine (dict of allowed transitions):**
  - `NEW → NEEDS_CLARIFICATION ↔ AWAITING_CONFIRMATION`
  - `AWAITING_CONFIRMATION → CONFIRMED | CANCELLED`
  - `CONFIRMED → CONFIRMED` (edit creates v+1)
  - `CONFIRMED → PACKED → OUT_FOR_DELIVERY → DELIVERED`
  - `CONFIRMED → CANCELLED`
  - Guards: confirm requires stock_ok, credit_ok and all lines resolved. An edit is allowed only when `status == CONFIRMED`. If `status ∈ {PACKED, …}`, reject the edit, tell the customer "order already packed," and send the owner an alert with the requested change. Only the owner can perform `PACKED`, through a `/packed <order_id>` command or a dashboard button.
  - Implement this with a plain dict plus one `transition(order, event)` function that raises on illegal moves. The `transitions` pip library is optional (I did not fetch its docs).
- An edit while still AWAITING_CONFIRMATION modifies the draft in place (no version bump). Versions exist only for post-confirmation changes. This matches the requirement to issue a v2 after confirmation.

### Gaps
- I fetched no dedicated source on order-versioning patterns in e-commerce or OMS. The design above is standard practice.

## 9. Duplicate detection and idempotency

### Takeaway
Use two layers. (1) Transport idempotency: deduplicate on the WhatsApp message id (`messages[].id`) in a `processed_messages` table, because Meta retries and duplicates deliveries. (2) Business duplicate detection: hash the normalized order content + sender. If an identical hash exists within 2 minutes, ask "You sent this same order 1 min ago. Place it again?" and do not create a second order silently.

### Cited Findings
- Meta retries failed WhatsApp webhook deliveries immediately, then at decreasing frequency for up to **7 days**. Retries go to all apps subscribed to the account, so one app's failure can cause duplicates in another. Any response other than HTTP 200 (including 202/204) counts as a failure — [Hookdeck WhatsApp webhooks guide](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts)
- Dedup keys: incoming messages use `messages[].id`, and statuses use `statuses[].id` + `statuses[].status`. Iterate over `entry[].changes[].value` because one POST can batch several updates (up to 1,000). Keep dedup keys for at least 7 days — [Hookdeck guide](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts)
- Meta does not guarantee ordering. Sort by `timestamp` (Unix seconds, so ties are possible). Recommended pattern: verify the signature, return 200 immediately, queue, and process in a worker. Median latency target ≤250 ms. Pair rate limit is one message per 6 s to the same user (error 131056) — [Hookdeck guide](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts)
- Related guidance: [YCloud: WhatsApp webhook reliability, retries and idempotency](https://www.ycloud.com/blog/whatsapp-webhook-reliability-retries-idempotency); [Meta webhooks overview](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview)

### Inferences
- `INSERT OR IGNORE INTO processed_messages(wa_message_id)`. If `rowcount == 0`, it is a duplicate: return 200 and stop. Do this in the same transaction as any order write.
- **Content hash:** `sha256(phone + '|' + ';'.join(sorted(f'{sku}:{qty_base}' for resolved lines)))`, computed after matching, so that "2 kg chawal" and "do kilo chawal" collide. Also keep a raw-text hash (normalized text) for the 2-minute window before matching, so retyped messages are caught cheaply. Store `content_hash` and `created_at` on orders and query `WHERE phone=? AND content_hash=? AND created_at > now-120s`.
- If the demo uses a WhatsApp sandbox, Twilio, or a simulated chat UI, the message-id field name differs (Twilio uses `MessageSid`). Abstract it as `inbound.message_id`.

### Gaps
- None material. Meta's own docs page was found but not fetched, so retry details come from Hookdeck's summary.

## 10. Loading catalog, stock and customers from files at runtime (validation and hot reload)

### Takeaway
Read CSV/XLSX/JSON with pandas (`read_csv`, `read_excel` with openpyxl, `read_json`). Validate each row with a Pydantic model and normalize column names. Load into SQLite with an atomic swap. Offer a `/reload` owner command, or watch the file's mtime, so judges' new files take effect without restarting.

### Cited Findings
- Prices and quantities parsed from files should be converted to `Decimal` from **strings**, not floats, to avoid binary representation error (`Decimal(3.14)` ≠ `Decimal('3.14')`) — [Python decimal docs](https://docs.python.org/3/library/decimal.html). Implication: read files with `dtype=str` and convert in the validator.

### Inferences
- **Loader steps:**
  1. Detect format by extension.
  2. Read with `pd.read_*(dtype=str, keep_default_na=False)`.
  3. Normalize headers (`strip().lower().replace(' ', '_')`) and map synonyms (`item_name|product|name → name`, `qty|stock|quantity → stock`, `rate|price → price`, `alias|aliases|other_names → aliases`).
  4. Parse aliases split on `,|;/`.
  5. Parse the bulk rule from free text with a regex (e.g. "10+ kg @ 300", "10kg:300", or separate columns `bulk_min_qty, bulk_price`).
  6. Validate with `class ProductIn(BaseModel)` (`sku: str`, `price: Decimal` > 0, `stock: Decimal` ≥ 0, `unit: Literal[...]` mapped through the unit table).
  7. Collect all row errors into a report rather than crashing.
  8. In one transaction, write to staging tables and then swap. Rebuild the alias index (normalized + phonetic keys) and the embedding cache (by text hash).
- A daily price-update file can be applied as new `prices` rows with `effective_from=today`, giving the "daily price updates" feature for free.
- Hot reload: a `/reload` WhatsApp command from the owner's number, or a FastAPI admin endpoint, is more predictable in a demo than a filesystem watcher (watchdog). Checking mtime on each request is a simple middle ground.
- No hardcoding: aliases, category synonyms, unit table, bulk rules and thresholds should all live in data/config files (`units.yaml`, `category_aliases.csv`). Judges can then extend them too, and the code stays generic.

### Gaps
- I did not fetch pandas or Pydantic docs this session. The usage above is standard API (`read_excel` requires `openpyxl` for .xlsx), but this session did not verify it against current versions.

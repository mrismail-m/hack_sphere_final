# Practice scenarios (input data, never read by app logic)

The brief's four sample scenarios, written as message files. Two consumers:

- `python -m backend.app.cli replay seed/practice/jt1_existing_customer.jsonl` sends each step through the
  running app's `/sim` chat (full pipeline: LLM extraction, domain, replies). Start the app first.
- `tests/test_eval.py` replays the same steps against the domain directly, using each step's `extraction`
  (what a correct extractor returns) instead of calling an LLM, and checks `expect`.

One JSON object per line:

| key | meaning |
|---|---|
| `customer` | `seed:N` = row N (1-based) of `seed/customers.csv`; `new` = a number the shop has never seen |
| `text` | what the customer types (or what a voice note / photo says) |
| `file` | optional media under `inputs/media/` (team-recorded voice notes / photos) instead of `text` |
| `tap` | press the button whose option key is this (`yes`, `confirm`, `undo`, ...) on the last reply |
| `owner` | owner step on the dashboard: `packed`, `out_for_delivery`, `delivered` (applies to the last order) |
| `delay_s` | wait before this step (duplicate window tests) |
| `extraction` | expected extractor output, for tests only |
| `expect` | expected outcome: `template`, `flags`, `total_paisa` (for tests and for the operator's eyes) |

"""U10: evaluation and practice replay against the deterministic layer (no LLM).

- tests/eval_messages.csv: ~30 team-written messages (never the brief's sentences) with the extraction a correct
  extractor would return and the expected outcome. Prints the pass rate; `pytest -s tests/test_eval.py`.
- seed/practice/*.jsonl: the brief's sample scenarios as input data (JT-1..JT-3), replayed step by step.
- New-data drill: a modified catalog is imported and used with no code change.
"""
import csv
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlmodel import Session, SQLModel, select

from backend.app.db import get_engine, init_db
from backend.app.domain import engine
from backend.app.importer.loader import import_dir, seed
from backend.app.importer.schemas import normalize_phone
from backend.app.models import Customer, Order

REPO = Path(__file__).resolve().parents[1]
EVAL_FILE = REPO / "tests" / "eval_messages.csv"
PRACTICE = REPO / "seed" / "practice"
LINE_DEFAULTS = {"raw_span": "", "item": "", "quantity": None, "quantity_text": None, "unit": "unknown",
                 "unit_text": None, "brand": None, "is_history_ref": False, "confidence": 0.9}
EDIT_DEFAULTS = {"op": "", "target": None, "quantity": None, "quantity_text": None, "unit": None,
                 "delivery_when": None}


def extraction(data: dict) -> SimpleNamespace:
    """Plain dict -> object with the pipeline Extraction's field names (stand-in, agents.md §8)."""
    return SimpleNamespace(
        intent=data.get("intent", "unclear"), transcript=None, intent_confidence=0.9,
        lines=[SimpleNamespace(**{**LINE_DEFAULTS, **ln}) for ln in data.get("lines", [])],
        edits=[SimpleNamespace(**{**EDIT_DEFAULTS, **e}) for e in data.get("edits", [])],
        answer_to_pending=None, payment_hint=data.get("payment_hint", "unknown"),
        stated_amount_rs=data.get("stated_amount_rs"), language="roman_urdu")


def ctx(cid: str, text: str | None, now: datetime, kind: str = "text") -> engine.TurnContext:
    return engine.TurnContext(cid, "sim", "eval", "roman_urdu", now, kind, raw_text=text)


def reseed() -> None:
    SQLModel.metadata.drop_all(get_engine())
    init_db()
    assert all(r.rows_err == 0 for r in seed())


def seed_customer(index: int) -> str:
    with (REPO / "seed" / "customers.csv").open(encoding="utf-8-sig") as f:
        phone = normalize_phone(list(csv.DictReader(f))[index - 1]["phone"])
    return engine.customer_pid(phone)


# ---------- eval file ----------

def _eval_customer(kind: str) -> str:
    if kind == "new":
        return engine.resolve_customer("+923470000001", "sim")[0]
    cid = seed_customer(1)
    if kind == "wholesale":
        with Session(get_engine()) as s:
            c = s.get(Customer, cid)
            c.customer_type = "wholesale"
            s.add(c)
            s.commit()
    return cid


def run_eval_row(row: dict) -> str | None:
    """None if the row passes, else what went wrong."""
    reseed()
    cid = _eval_customer(row["customer"])
    line = {}
    if row["item"]:
        line = {"raw_span": row["text"], "item": row["item"], "quantity_text": row["quantity_text"] or None,
                "unit_text": row["unit_text"] or None, "brand": row["brand"] or None,
                "is_history_ref": row["history_ref"] == "1", "confidence": float(row["confidence"] or 0.9)}
    data = {"intent": row["intent"], "lines": [line] if line else [],
            "payment_hint": row["payment_hint"] or "unknown",
            "stated_amount_rs": int(row["stated_amount_rs"]) if row["stated_amount_rs"] else None}
    result = engine.handle_extraction(ctx(cid, row["text"], datetime.now(timezone.utc)), extraction(data))
    last = result.replies[-1] if result.replies else None
    got = last.template_key if last else None
    problems = []
    if got != row["expect_template"]:
        problems.append(f"template {got} != {row['expect_template']}")
    if row["expect_flag"] and row["expect_flag"] not in result.flags:
        problems.append(f"flag {row['expect_flag']} missing (got {result.flags})")
    if last is not None and got == "confirm_summary":
        if row["expect_item"] and row["expect_item"] not in last.facts["lines"][0]["name"]:
            problems.append(f"item {last.facts['lines'][0]['name']} lacks {row['expect_item']}")
        if row["expect_total"] and last.facts["total"] != int(row["expect_total"]):
            problems.append(f"total {last.facts['total']} != {row['expect_total']}")
    asks = [p for p in result.replies if p.template_key.startswith("ask_") or p.template_key == "confirm_summary"]
    if len(asks) > 1:
        problems.append("more than one question")
    return "; ".join(problems) or None


def test_eval_messages_pass_rate(fresh_db, capsys):
    with EVAL_FILE.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 30
    failures = {row["id"]: err for row in rows if (err := run_eval_row(row))}
    rate = (len(rows) - len(failures)) / len(rows)
    with capsys.disabled():
        print(f"\neval: {len(rows) - len(failures)}/{len(rows)} passed ({rate:.0%})")
        for rid, err in failures.items():
            print(f"  #{rid}: {err}")
    assert not failures


# ---------- practice scenarios (brief samples as data) ----------

def replay(path: Path) -> list:
    """Run a practice file through the domain. Returns (step, result) pairs."""
    reseed()
    now = datetime.now(timezone.utc)
    new_cid = engine.resolve_customer("+923470009999", "sim")[0]
    last_plan: dict[str, object] = {}
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        step = json.loads(raw)
        now += timedelta(seconds=step.get("delay_s", 1))
        if "owner" in step:
            with Session(get_engine()) as s:
                order = s.exec(select(Order).where(Order.channel != "import").order_by(Order.created_at.desc())).first()
            result = engine.set_order_status(order.id, step["owner"], "owner")
            assert result.flags == [], result.flags
            continue
        who = step["customer"]
        cid = new_cid if who == "new" else seed_customer(int(who.split(":")[1]))
        if "tap" in step:
            plan = last_plan[cid]
            option = next(o for o in plan.options if o.id.endswith(":" + step["tap"]))
            result = engine.handle_interactive(ctx(cid, None, now, "interactive"), option.id)
        else:
            result = engine.handle_extraction(ctx(cid, step["text"], now), extraction(step["extraction"]))
        if result.replies:
            last_plan[cid] = result.replies[-1]
        out.append((step, result))
    return out


@pytest.mark.parametrize("name", ["jt1_existing_customer", "jt2_edits", "jt3_risk_batch"])
def test_practice_scenario(fresh_db, name):
    for step, result in replay(PRACTICE / f"{name}.jsonl"):
        expect = step.get("expect") or {}
        keys = [p.template_key for p in result.replies]
        where = step.get("text") or step.get("tap")
        # an owner-routed message may be followed by the still-pending question, so look at every reply
        assert expect.get("template", keys[-1]) in keys, (where, keys)
        last = next(p for p in result.replies if p.template_key == expect.get("template", keys[-1]))
        for flag in expect.get("flags", []):
            assert flag in result.flags, (where, flag, result.flags)
        if "total_paisa" in expect:
            total = last.facts.get("total", last.facts.get("total_after"))
            assert total == expect["total_paisa"], (where, total)


def test_brief_sentences_stay_out_of_app_code():
    """No sample sentence from the brief in backend/app (README §6): they live only in seed/practice."""
    needles = []
    for path in PRACTICE.glob("*.jsonl"):
        for raw in path.read_text(encoding="utf-8").splitlines():
            if raw.strip() and json.loads(raw).get("text"):
                needles.append(json.loads(raw)["text"].lower().rstrip("."))
    for src in (REPO / "backend" / "app").rglob("*.py"):
        body = src.read_text(encoding="utf-8").lower()
        for needle in needles:
            assert needle not in body, f"{needle!r} found in {src}"


# ---------- judges' new data drill ----------

def test_new_catalog_is_imported_and_used(fresh_db, tmp_path):
    """Judges bring new prices, stock and a product we have never seen: import, then order it."""
    reseed()
    drill = tmp_path / "inputs"
    drill.mkdir()
    rows = list(csv.DictReader((REPO / "seed" / "products.csv").open(encoding="utf-8-sig")))
    for r in rows:
        if r["unit"] == "kg":
            r["price"] = str(int(r["price"]) + 10)
    rows.append({**{k: "" for k in rows[0]}, "sku": "DAAL-01", "item_name": "Masoor Daal",
                 "aliases": "daal, masoor", "unit": "kg", "price": "300", "bulk_rule": "None", "stock": "25 kg"})
    with (drill / "products.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    shutil.copy(REPO / "seed" / "customers.csv", drill / "customers.csv")
    assert all(r.rows_err == 0 for r in import_dir(drill))

    cid = seed_customer(1)
    data = {"intent": "new_order", "lines": [{"raw_span": "2 kilo masoor daal", "item": "masoor daal",
                                              "quantity_text": "2", "unit_text": "kilo"}]}
    summary = engine.handle_extraction(ctx(cid, None, datetime.now(timezone.utc)), extraction(data)).replies[-1]
    assert summary.template_key == "confirm_summary"
    assert summary.facts["lines"][0]["name"] == "Masoor Daal" and summary.facts["total"] == 60000


def test_cli_replay_runs_practice_file_through_sim(seeded_db, monkeypatch):
    """`cli replay` drives the real /sim endpoint and orchestrator; only the LLM call is stubbed with the
    file's own extraction."""
    from fastapi.testclient import TestClient

    from backend.app.config import get_settings
    from backend.app.main import app
    from backend.app.pipeline.extract import TextExtraction
    from backend.app.pipeline.langdetect import detect_language
    from backend.app.pipeline.schemas import Extraction
    from backend.app.replay import replay as run_replay

    path = PRACTICE / "jt1_existing_customer.jsonl"
    by_text = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        step = json.loads(raw)
        if step.get("text"):
            ex = step["extraction"]
            by_text[step["text"]] = Extraction(
                transcript=None, intent=ex["intent"], intent_confidence=0.9,
                lines=[{**LINE_DEFAULTS, **ln} for ln in ex.get("lines", [])],
                edits=[{**EDIT_DEFAULTS, **e} for e in ex.get("edits", [])], answer_to_pending=None,
                payment_hint=ex.get("payment_hint", "unknown"), stated_amount_rs=ex.get("stated_amount_rs"),
                language="roman_urdu")

    async def fake_extract(router, trace_id, text, **kwargs):
        return TextExtraction(by_text[text], detect_language(text), text, ())

    from backend.app.safety.ratelimit import RateLimiter

    monkeypatch.setattr("backend.app.pipeline.orchestrator.extract_text", fake_extract)
    # own limiter: this test must not use up the shared per-customer message budget other tests rely on
    monkeypatch.setattr("backend.app.pipeline.orchestrator._rate_limiter", lambda: RateLimiter(1000, 60))
    monkeypatch.setattr(get_settings(), "channels", "sim")
    lines: list[str] = []
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9124)) as client:
        problems = run_replay(path, client, out=lines.append, sleep=False)
    assert problems == 0, lines
    with Session(get_engine()) as s:
        assert s.exec(select(Order).where(Order.status == "confirmed")).one()

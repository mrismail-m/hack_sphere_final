"""A5 tests for localized replies, checked facts and the seeded simulator flow."""

import json

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.domain.contracts import Option, ReplyPlan
from backend.app.llm.result import ModelReply
from backend.app.llm.router import TextRouter
from backend.app.main import app
from backend.app.models import Customer, Order
from backend.app.pipeline import orchestrator
from backend.app.pipeline.schemas import Extraction, Line
from backend.app.replies.render import render
from backend.app.replies.validator import validate_reply

ITEM = {"name": "Fennel seeds", "unit": "pack", "price": 2500}
LINE = {"name": ITEM["name"], "qty_display": "2 packs", "unit_price": 2500, "line_total": 5000}
SUMMARY = {
    "order_id": "ORD-1", "version": 1, "lines": [LINE], "total": 5000,
    "balance_before": 1000, "balance_after": 6000, "limit": 10000,
    "payment_mode": "credit", "delivery": "2026-12-06",
}
OPTIONS = [Option(f"q1:{key}", key.title()) for key in ("confirm", "edit", "cancel")]

CASES = {
    "greeting_consent": {"shop_name": "Shop"},
    "ask_item_choice": {"item_text": "fennel", "candidates": [ITEM], "unknown": False},
    "ask_did_you_mean": {"suggestion": ITEM},
    "ask_history_confirm": {"lines": [LINE]},
    "ask_substitute": {"original": ITEM, "substitute": {"name": "Mint", "price": 2400},
                       "diff": -100, "line_diff": -200, "qty_display": "2 packs"},
    "ask_quantity": {"item_name": ITEM["name"]},
    "ask_unit_conflict": {"item_name": ITEM["name"], "a": {"qty_display": "2 packs", "price": 5000},
                          "b": {"qty_display": "2 crates", "price": 50000}},
    "ask_unit_ambiguous": {"item_name": ITEM["name"], "unit_text": "bag"},
    "ask_qty_sanity": {"item_name": ITEM["name"], "asked": {"qty_display": "200 packs"},
                       "suggested": {"qty_display": "2 packs"}},
    "ask_exceeds_stock": {"item_name": ITEM["name"], "available": {"qty_display": "1 pack"}},
    "ask_low_confidence_line": {"raw_span": "two packs"},
    "ask_duplicate": {"seconds_ago": 60},
    "ask_credit_limit": {"total": 5000, "balance": 1000, "limit": 4000},
    "confirm_summary": SUMMARY,
    "order_confirmed": {"order_id": "ORD-1", "version": 1, "total": 5000},
    "v2_diff": {"order_id": "ORD-1", "version": 2, "changed": [], "removed": [LINE], "added": [],
                "unchanged": [], "total_before": 5000, "total_after": 0, "delta": -5000},
    "edit_blocked_packed": {"order_id": "ORD-1", "requested_change": "remove item"},
    "holding_owner": {"reason": "credit"},
    "owner_result": {"outcome": "approved", "order_id": "ORD-1"},
    "cancelled": {"order_id": "ORD-1"},
    "price_info": {"item": {**ITEM, "available": "2 packs"}},
    "balance_info": {"balance": 1000, "limit": 4000},
    "ask_what_change": {"order_id": "ORD-1"},
    "rate_limited": {},
    "media_rejected": {},
    "voice_unclear": {},
    "photo_unclear": {},
    "sorry_retry": {},
}


@pytest.mark.parametrize("key", CASES)
@pytest.mark.parametrize("language", ("english", "roman_urdu", "urdu"))
def test_every_template_passes_the_validator_and_length_limits(key, language):
    plan = ReplyPlan(key, CASES[key], OPTIONS if key == "confirm_summary" else [])
    message = render(plan, "+10000000000", language)
    assert 0 < len(message.text) <= (1024 if message.buttons else 4096)
    assert not validate_reply(plan, message.text, language)
    assert all(len(button.title) <= 20 for button in message.buttons)


def test_validator_rejects_price_variant_missing_line_and_premature_confirmation():
    plan = ReplyPlan("confirm_summary", SUMMARY, OPTIONS)
    text = render(plan, "+10000000000", "english").text
    assert "PRICE_MISMATCH" in validate_reply(plan, text.replace("Rs 50", "Rs 99"), "english")
    assert "LINE_FACT_MISMATCH" in validate_reply(plan, text.replace("Fennel seeds", "Ground fennel"), "english")
    truncated = "\n".join(line for line in text.splitlines() if not line.startswith("- "))
    assert "MISSING_OR_EXTRA_LINES" in validate_reply(plan, truncated, "english")
    assert "PREMATURE_CONFIRMATION" in validate_reply(plan, text + "\nOrder ORD-1 confirmed.", "english")


def test_inconsistent_total_and_open_questions_cannot_send_confirm_controls():
    plan = ReplyPlan("confirm_summary", {**SUMMARY, "total": 9999, "remaining_questions": 1}, OPTIONS)
    message = render(plan, "+10000000000", "english")
    assert not message.buttons
    assert "contact the shop" in message.text


def test_lists_preserve_ids_and_use_unique_titles():
    plan = ReplyPlan("ask_item_choice", CASES["ask_item_choice"], [
        Option(f"q3:item-{i}", "A long name shared across every option", "d" * 90) for i in range(5)
    ])
    message = render(plan, "+10000000000", "english")
    assert not message.buttons and len(message.list_rows) == 5
    assert [row.id for row in message.list_rows] == [option.id for option in plan.options]
    assert len({row.title for row in message.list_rows}) == 5
    assert all(len(row.title) <= 24 and len(row.description or "") <= 72 for row in message.list_rows)


def test_seed_sim_order_substitute_summary_and_confirmation(seeded_db, monkeypatch):
    def line(item, quantity, quantity_text, unit, *, history=False):
        return Line(
            raw_span=item, item=item, quantity=quantity, quantity_text=quantity_text,
            unit=unit, unit_text=None if history else unit, brand=None,
            is_history_ref=history, confidence=0.96,
        )

    extraction = Extraction(
        transcript=None, intent="new_order", intent_confidence=0.99,
        lines=[
            line("chawal", 2, "2", "kg"),
            line("anday", 1.5, "dedh", "dozen"),
            line("doodh", None, None, "unknown", history=True),
        ],
        edits=[], answer_to_pending=None, payment_hint="unknown", stated_amount_rs=None,
        language="english",
    )

    class Provider:
        async def generate(self, model, instructions, prompt, schema):
            assert json.loads(prompt)["message"]
            return ModelReply(extraction.model_dump_json(), {"total_tokens": 15}, input_tokens=10, output_tokens=5)

    fixture_router = TextRouter(
        Provider(), None, groq_primary="test", groq_fallback="fallback", gemini_model="test",
    )
    monkeypatch.setattr(orchestrator, "_router", lambda: fixture_router)
    monkeypatch.setattr(get_settings(), "channels", "sim")
    with Session(seeded_db) as db:
        phone = db.exec(select(Customer.phone_e164).where(Customer.credit_limit_paisa > 0)).one()
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9234)) as client:
        assert client.get("/sim/session").status_code == 200

        def send(**fields):
            response = client.post("/sim/inbound", json={"sender_e164": phone, **fields})
            assert response.status_code == 200
            return response.json()["replies"]

        replies = send(text="Please send the items from today's practice list.")
        prompts = [reply for reply in replies if reply["buttons"]]
        assert len(prompts) == 1
        question = prompts[0]
        assert "Rs 20 cheaper" in question["text"]
        yes = next(button for button in question["buttons"] if button["id"].endswith(":yes"))

        summary = send(interactive_id=yes["id"])[-1]
        assert summary["buttons"][0]["title"] == "Confirm Rs 1,450"
        assert "Rs 1,450" in summary["text"] and "Rs 2,650" in summary["text"]
        done = send(interactive_id=summary["buttons"][0]["id"])
        confirmed = next(reply for reply in done if "confirmed" in reply["text"])
        assert next(reply for reply in done if "attachment" in reply)["attachment"]["filename"].endswith("-v1-en.pdf")
        assert "confirmed" in confirmed["text"] and "Rs 1,450" in confirmed["text"]

    with Session(seeded_db) as db:
        new_orders = db.exec(select(Order).where(Order.status == "confirmed", Order.channel == "sim")).all()
        assert len(new_orders) == 1

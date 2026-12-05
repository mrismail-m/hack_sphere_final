import asyncio
import json

from backend.app.llm.result import ModelReply
from backend.app.llm.router import TextRouter
from backend.app.pipeline.extract import extract_text
from backend.app.pipeline.langdetect import detect_language
from backend.app.safety.ratelimit import RateLimiter


def test_private_content_is_scrubbed_before_text_extraction(client):
    captured = {}

    class Client:
        async def generate(self, model, instructions, prompt, schema):
            captured.update(json.loads(prompt))
            return ModelReply(json.dumps({
                "transcript": None,
                "intent": "new_order",
                "intent_confidence": 0.9,
                "lines": [
                    {
                        "raw_span": "ek pack elaichi", "item": "elaichi",
                        "quantity": 1, "quantity_text": "ek", "unit": "pack",
                        "unit_text": "pack", "brand": None, "is_history_ref": False, "confidence": 0.9,
                    },
                    {
                        "raw_span": "aur zeera", "item": "zeera",
                        "quantity": None, "quantity_text": None, "unit": "unknown",
                        "unit_text": None, "brand": None, "is_history_ref": False, "confidence": 0.8,
                    },
                ],
                "edits": [],
                "answer_to_pending": None,
                "payment_hint": "unknown",
                "stated_amount_rs": None,
                "language": "roman_urdu",
            }), {"prompt_tokens": 12}, input_tokens=12)

    router = TextRouter(Client(), None, groq_primary="a", groq_fallback="b", gemini_model="c")
    result = asyncio.run(extract_text(
        router, "trace", "Ali bhai, ek pack elaichi aur zeera bhej. 0300 123 4567",
        recent_turns=["Credit balance: Rs 230", "CNIC 11111-2222222-3"],
        pending_question="Accept the substitute for Rs 220?",
        private_values=["Ali"],
    ))
    assert captured["message"] == "<PRIVATE> bhai, ek pack elaichi aur zeera bhej. <PHONE>"
    assert captured["recent_turns"] == ["<BALANCE>", "CNIC <CNIC>"]
    assert captured["pending_question"] == "Accept the substitute for <AMOUNT>?"
    assert result.extraction.language == "roman_urdu"
    assert [line.raw_span for line in result.extraction.lines] == ["ek pack elaichi", "aur zeera"]
    assert result.extraction.lines[1].quantity is None


def test_language_and_rate_limit():
    assert detect_language("پودینہ دے دیں").primary_language == "urdu"
    assert detect_language("Please chai patti bhej").primary_language == "mixed"
    now = [0.0]
    limiter = RateLimiter(2, 10, clock=lambda: now[0])
    assert limiter.allow("customer1") and limiter.allow("customer1")
    assert not limiter.allow("customer1")
    assert limiter.allow("customer2")
    now[0] = 5
    assert limiter.allow("customer1")

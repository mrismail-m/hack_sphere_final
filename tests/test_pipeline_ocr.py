"""Photo OCR fallback and one-question handling for a blurred line."""

import asyncio
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.main import app
from backend.app.models import Customer, Span, Trace
from backend.app.pipeline import ocr


def clear_row():
    return ocr.OCRLine(
        raw_line="1 kg sugar", script="latin", item="sugar", quantity=1,
        quantity_text="1", unit="kg", unit_text="kg", brand=None,
        confidence=0.99, illegible=False,
    )


def test_photo_uses_groq_when_gemini_cannot_read_the_image(client, monkeypatch):
    calls = []

    async def missed(trace_id, data, mime):
        calls.append("gemini")
        return None

    async def fallback(trace_id, data, mime):
        calls.append("groq")
        row = clear_row().model_copy(update={"raw_line": "1 kg sugar 0300 123 4567"})
        return ocr.PhotoOCR(lines=[row], language="english")

    monkeypatch.setattr(ocr, "_gemini", missed)
    monkeypatch.setattr(ocr, "_groq", fallback)
    result = asyncio.run(ocr.extract_photo("photo-fallback", b"normalized image", "image/jpeg"))
    assert calls == ["gemini", "groq"]
    assert result.extraction.lines[0].unit == "kg"
    assert result.redacted_text == "1 kg sugar <PHONE>"


def test_blurred_photo_line_asks_one_question_and_records_flag(seeded_db, monkeypatch):
    async def mock_gemini(trace_id, data, mime):
        assert mime == "image/jpeg"
        assert data.startswith(b"\xff\xd8")
        blurred = ocr.OCRLine(
            raw_line="smudged line", script="unknown", item=None, quantity=None,
            quantity_text=None, unit=None, unit_text=None, brand=None,
            confidence=0.1, illegible=True,
        )
        return ocr.PhotoOCR(lines=[clear_row(), blurred], language="english")

    monkeypatch.setattr(ocr, "_gemini", mock_gemini)
    monkeypatch.setattr(get_settings(), "channels", "sim")
    with Session(seeded_db) as session:
        customer = session.exec(select(Customer).where(Customer.credit_limit_paisa > 0)).one()
        phone = customer.phone_e164
    source = BytesIO()
    Image.new("RGB", (80, 60), "white").save(source, "PNG")

    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9300)) as client:
        client.get("/sim/session")
        response = client.post("/sim/inbound", data={"sender_e164": phone}, files={
            "media": ("list.png", source.getvalue(), "image/png")
        })
        assert response.status_code == 200
        result = response.json()
        questions = [reply["text"] for reply in result["replies"] if "?" in reply["text"]]
        assert len(questions) == 1
        assert "smudged line" in questions[0]

    with Session(seeded_db) as session:
        trace = session.exec(select(Trace).where(Trace.provider_msg_id == result["message_id"])).one()
        result_span = session.exec(select(Span).where(
            Span.trace_id == trace.trace_id,
            Span.step == "photo_extraction",
        )).one()
        assert "OCR_ILLEGIBLE" in trace.flags
        assert result_span.output_json["lines"][1]["illegible"] is True

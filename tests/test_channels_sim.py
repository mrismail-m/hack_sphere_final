from fastapi.testclient import TestClient
from sqlmodel import Session, select

from backend.app.channels import outbound
from backend.app.channels.base import Button, OutgoingMessage
from backend.app.config import get_settings
from backend.app.domain import engine
from backend.app.pipeline.extract import TextExtraction
from backend.app.pipeline.langdetect import detect_language
from backend.app.pipeline.schemas import Extraction
from backend.app.db import get_engine
from backend.app.main import app
from backend.app.models.system import Message
from backend.app.pipeline import orchestrator


def test_sim_text_round_trip_persists_redacted_replies(monkeypatch):
    async def fake_extract(router, trace_id, text, **kwargs):
        return TextExtraction(
            Extraction(
                transcript=None, intent="unclear", intent_confidence=0,
                lines=[], edits=[], answer_to_pending=None, payment_hint="unknown",
                stated_amount_rs=None, language="english",
            ),
            detect_language(text), text, (),
        )

    monkeypatch.setattr("backend.app.pipeline.orchestrator.extract_text", fake_extract)
    monkeypatch.setattr(engine, "handle_extraction", lambda ctx, extraction: engine._echo(ctx.raw_text))
    monkeypatch.setattr(get_settings(), "channels", "sim")
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9123)) as client:
        assert client.post("/sim/inbound", json={}).status_code == 403
        session = client.get("/sim/session")
        assert session.status_code == 200
        assert "httponly" in session.headers["set-cookie"].lower()
        phone = session.json()["new_number"]
        payload = {"sender_e164": phone, "text": "Call me at 0300 123 4567."}
        assert client.post("/sim/inbound", json=payload, headers={"Origin": "http://other"}).status_code == 403
        response = client.post("/sim/inbound", json=payload)
        assert response.status_code == 200
        result = response.json()
        assert result["replies"][0]["text"] == "Call me at <PHONE>."
        with Session(get_engine()) as db:
            rows = db.exec(select(Message).where(
                (Message.provider_msg_id == result["message_id"])
                | (Message.reply_for_msg_id == result["message_id"])
            )).all()
        assert {row.direction for row in rows} == {"in", "out"}
        assert {row.text_redacted for row in rows} == {"Call me at <PHONE>."}


def test_sim_forwards_media_and_interactive_selection(monkeypatch):
    monkeypatch.setattr(get_settings(), "channels", "sim")
    received = []

    async def fake_pipeline(message):
        received.append(message)
        outgoing = OutgoingMessage(
            to_e164=message.sender_e164,
            text="Choose one",
            buttons=[Button("q3:yes", "Yes")],
            document=b"%PDF-1.4",
            filename="receipt.pdf",
            reply_for_msg_id=message.provider_msg_id,
        )
        await outbound.send(outgoing)

    monkeypatch.setattr(orchestrator, "process_message", fake_pipeline)
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9123)) as client:
        phone = client.get("/sim/session").json()["new_number"]
        response = client.post(
            "/sim/inbound", data={"sender_e164": phone},
            files={"media": ("note.ogg", b"OggS\x00example", "audio/ogg")},
        )
        assert response.status_code == 200
        reply = response.json()["replies"][0]
        assert received[-1].type == "audio"
        assert received[-1].media_mime == "audio/ogg"
        assert received[-1].media_bytes == b"OggS\x00example"
        assert reply["buttons"] == [{"id": "q3:yes", "title": "Yes"}]
        assert client.get(reply["attachment"]["url"]).content == b"%PDF-1.4"
        with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9124)) as another:
            another.get("/sim/session")
            assert another.get(reply["attachment"]["url"]).status_code == 404
        response = client.post("/sim/inbound", json={"sender_e164": phone, "interactive_id": "q3:yes"})
        assert response.status_code == 200
        assert received[-1].type == "interactive" and received[-1].interactive_id == "q3:yes"
        assert client.post("/sim/inbound", data={"sender_e164": phone}, files={
            "media": ("bad.ogg", b"not audio", "audio/ogg"),
        }).status_code == 415


def test_sim_is_not_accessible_through_an_external_hostname(monkeypatch):
    monkeypatch.setattr(get_settings(), "channels", "sim")
    with TestClient(app, base_url="https://public.example", client=("127.0.0.1", 9123)) as client:
        assert client.get("/sim/session").status_code == 404


def test_sim_real_domain_can_deliver_the_starter_retry(monkeypatch):
    async def unrecognized(router, trace_id, text, **kwargs):
        extraction = Extraction(
            transcript=None, intent="unclear", intent_confidence=0,
            lines=[], edits=[], answer_to_pending=None, payment_hint="unknown",
            stated_amount_rs=None, language="english",
        )
        return TextExtraction(extraction, detect_language(text), text, ())

    monkeypatch.setattr("backend.app.pipeline.orchestrator.extract_text", unrecognized)
    monkeypatch.setattr(get_settings(), "channels", "sim")
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9123)) as client:
        phone = client.get("/sim/session").json()["new_number"]
        result = client.post("/sim/inbound", json={"sender_e164": phone, "text": "Please help."})
        assert result.status_code == 200
        assert "Could you send your order again?" in [reply["text"] for reply in result.json()["replies"]]
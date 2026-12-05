import asyncio
from datetime import UTC, datetime
import sys
from types import ModuleType, SimpleNamespace

from sqlmodel import Session, select

from backend.app.db import get_engine
from backend.app.models.system import ProcessedMessage, Span
from backend.app.pipeline import orchestrator


def test_duplicate_interactive_turn_is_sent_only_once(client, monkeypatch):
    sent = []
    channels = ModuleType("backend.app.channels")
    base = ModuleType("backend.app.channels.base")
    base.OutgoingMessage = SimpleNamespace

    async def send(message):
        sent.append(message)
        return SimpleNamespace(ok=True)

    channels.outbound = SimpleNamespace(send=send)
    monkeypatch.setitem(sys.modules, channels.__name__, channels)
    monkeypatch.setitem(sys.modules, base.__name__, base)
    message = SimpleNamespace(
        channel="sim", provider_msg_id="integration-check-1", sender_e164="+923451234567",
        ts=datetime.now(UTC), type="interactive", text=None, media_bytes=None,
        interactive_id="q12:yes",
    )

    async def run():
        await asyncio.gather(orchestrator.process_message(message), orchestrator.process_message(message))

    asyncio.run(run())
    assert len(sent) == 1
    assert sent[0].reply_for_msg_id == message.provider_msg_id
    with Session(get_engine()) as session:
        stored = session.get(ProcessedMessage, (message.channel, message.provider_msg_id))
        assert stored is not None and stored.status == "processed"
        flags = session.exec(select(Span.risk_flags).where(Span.step == "dedupe")).all()
        assert ["TRANSPORT_DUPLICATE"] in flags


def test_sim_pipeline_persists_reported_token_usage(monkeypatch):
    from fastapi.testclient import TestClient

    from backend.app.config import get_settings
    from backend.app.llm.result import ModelReply
    from backend.app.llm.router import TextRouter
    from backend.app.main import app
    from backend.app.models.system import Trace
    from backend.app.pipeline.schemas import Extraction

    class FakeProvider:
        async def generate(self, model, instructions, prompt, schema):
            reply = Extraction(
                transcript=None, intent="greeting", intent_confidence=1, lines=[],
                edits=[], answer_to_pending=None, payment_hint="unknown",
                stated_amount_rs=None, language="english",
            )
            return ModelReply(
                reply.model_dump_json(),
                {"prompt_tokens": 9, "completion_tokens": 4, "total_tokens": 13},
                input_tokens=9, output_tokens=4,
            )

    router = TextRouter(
        FakeProvider(), None, groq_primary="test", groq_fallback="test-fallback",
        gemini_model="unused",
    )
    monkeypatch.setattr(orchestrator, "_router", lambda: router)
    monkeypatch.setattr(get_settings(), "channels", "sim")
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9123)) as client:
        phone = client.get("/sim/session").json()["new_number"]
        response = client.post("/sim/inbound", json={"sender_e164": phone, "text": "Hello"})
        assert response.status_code == 200
        provider_id = response.json()["message_id"]
    with Session(get_engine()) as session:
        trace = session.exec(select(Trace).where(Trace.provider_msg_id == provider_id)).one()
        span = session.exec(select(Span).where(Span.trace_id == trace.trace_id, Span.provider == "groq")).one()
        assert trace.total_tokens == 13
        assert span.tokens_reported and span.input_tokens == 9 and span.output_tokens == 4

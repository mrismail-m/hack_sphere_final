"""A6 tests for parallel audio extraction and the Whisper fallback."""

import asyncio

import pytest

from backend.app.llm.result import ModelReply
from backend.app.llm.router import TextRouter
from backend.app.pipeline import stt
from backend.app.pipeline.schemas import Extraction, Line


def _payload(transcript):
    return Extraction(
        transcript=transcript, intent="new_order", intent_confidence=0.95,
        lines=[Line(raw_span="do pack zeera", item="zeera", quantity=2,
                    quantity_text="do", unit="pack", unit_text="pack", brand=None,
                    is_history_ref=False, confidence=0.95)],
        edits=[], answer_to_pending=None, payment_hint="unknown", stated_amount_rs=None,
        language="roman_urdu",
    )


class TextProvider:
    def __init__(self):
        self.calls = 0

    async def generate(self, model, instructions, prompt, schema):
        self.calls += 1
        assert "zeera" in prompt
        assert "0300 123 4567" not in prompt
        return ModelReply(_payload(None).model_dump_json(), None)


def _router(provider=None):
    return TextRouter(provider, None, groq_primary="text", groq_fallback="fallback", gemini_model="unused")


def test_whisper_confidence_uses_logprobs_and_rejects_silence():
    assert stt.confidence([{"avg_logprob": -1}, {"avg_logprob": -3}]) == pytest.approx(0.135335, abs=1e-6)
    assert stt.confidence([{"no_speech_prob": 0.7, "avg_logprob": -0.1}]) == 0
    assert stt.confidence([{"compression_ratio": 2.5}]) == 0
    assert stt.confidence([]) is None


def test_native_audio_and_whisper_start_in_parallel(client, monkeypatch):
    async def run():
        started = asyncio.Event()

        async def gemini(trace_id, data, mime, budget, private):
            assert budget.take()
            await asyncio.wait_for(started.wait(), timeout=1)
            return _payload("do pack zeera")

        async def whisper(trace_id, data, mime, prompt, budget, private, maximum):
            assert budget.take()
            assert "zeera" in prompt
            started.set()
            return stt.Speech("do pack zeera", 0.9, 4.0)

        monkeypatch.setattr(stt, "_gemini", gemini)
        monkeypatch.setattr(stt, "_whisper", whisper)
        return await stt.extract_voice(_router(), "voice-parallel", b"OggS", "audio/ogg", terms=["zeera"])

    result = asyncio.run(run())
    assert result is not None and result.confidence == 0.9
    assert result.parsed.extraction.transcript == "do pack zeera"
    assert result.parsed.extraction.language == "roman_urdu"


def test_whisper_text_can_extract_if_gemini_fails(client, monkeypatch):
    async def gemini(trace_id, data, mime, budget, private):
        assert budget.take()
        return None

    async def whisper(trace_id, data, mime, prompt, budget, private, maximum):
        assert budget.take()
        return stt.Speech("do pack zeera 0300 123 4567", 0.89, 5.0)

    monkeypatch.setattr(stt, "_gemini", gemini)
    monkeypatch.setattr(stt, "_whisper", whisper)
    provider = TextProvider()
    result = asyncio.run(stt.extract_voice(_router(provider), "voice-fallback", b"OggS", "audio/ogg"))
    assert result is not None and provider.calls == 1
    assert result.parsed.extraction.lines[0].quantity == 2
    assert result.parsed.extraction.transcript == "do pack zeera <PHONE>"

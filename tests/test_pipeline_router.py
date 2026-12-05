import asyncio
from collections import deque

from google import genai
from groq import AsyncGroq
import httpx
import pytest

from backend.app.llm.gemini_client import GeminiClient
from backend.app.llm.groq_client import GroqClient
from backend.app.llm.result import ModelReply, ProviderError
from backend.app.llm.router import ExtractionUnavailable, TextRouter
from backend.app.pipeline.schemas import Extraction


class FakeClient:
    def __init__(self, calls, *results):
        self.calls = calls
        self.results = deque(results)

    async def generate(self, model, instructions, prompt, schema):
        self.calls.append((model, prompt))
        result = self.results.popleft()
        if isinstance(result, Exception):
            raise result
        return result


def greeting() -> ModelReply:
    return ModelReply(
        Extraction(
            transcript=None, intent="greeting", intent_confidence=1, lines=[], edits=[],
            answer_to_pending=None, payment_hint="unknown", stated_amount_rs=None,
            language="english",
        ).model_dump_json(),
        {"input_tokens": 10},
        input_tokens=10,
    )


def router(groq, gemini, **kwargs):
    return TextRouter(
        groq, gemini, groq_primary="primary", groq_fallback="fallback", gemini_model="gemini",
        **kwargs,
    )


def test_routes_and_cache_after_two_groq_failures(client):
    calls = []
    llm = router(
        FakeClient(calls, ProviderError(500), ProviderError(503)),
        FakeClient(calls, greeting(), greeting()),
    )

    async def run():
        assert (await llm.extract("t1", "Listen", "Hello")).intent == "greeting"
        await llm.extract("t2", "Listen", "Hello again")
        await llm.extract("t3", "Listen", "Hello again")

    asyncio.run(run())
    assert [model for model, _ in calls] == ["primary", "fallback", "gemini", "gemini"]


def test_caps_attempts_and_includes_repair_hint(client):
    calls = []
    invalid = ModelReply("{}", None)
    llm = router(FakeClient(calls, invalid, invalid), FakeClient(calls, invalid))
    with pytest.raises(ExtractionUnavailable):
        asyncio.run(llm.extract("t", "Listen", "Hello"))

    assert [model for model, _ in calls] == ["primary", "fallback", "gemini"]
    assert "failed validation" in calls[1][1]


@pytest.mark.parametrize("status", (401, 403, 429))
def test_auth_and_rate_limit_skip_second_groq_model(status, client):
    now = [10.0]
    calls = []
    llm = router(
        FakeClient(calls, ProviderError(status, retry_after=2), greeting()),
        FakeClient(calls, greeting(), greeting()),
        clock=lambda: now[0],
    )

    async def run():
        await llm.extract("t1", "Listen", "Hello")
        now[0] += 3
        await llm.extract("t2", "Listen", "Goodbye")

    asyncio.run(run())
    assert [model for model, _ in calls] == [
        "primary", "gemini", "primary" if status == 429 else "gemini"
    ]


def test_groq_client_parses_async_raw_response(monkeypatch):
    def respond(request):
        return httpx.Response(
            200,
            headers={"x-ratelimit-remaining-tokens": "100"},
            json={
                "id": "mock", "created": 1, "object": "chat.completion", "model": "mock",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "{}"},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 20, "completion_tokens": 7, "total_tokens": 27},
            },
        )

    def factory(**kwargs):
        return AsyncGroq(
            **kwargs, base_url="https://groq.invalid/openai/v1",
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
        )

    monkeypatch.setattr("groq.AsyncGroq", factory)

    async def run():
        sdk = GroqClient(api_key="mock", timeout=2)
        try:
            return await sdk.generate("mock", "Extract", "Hello", Extraction.model_json_schema())
        finally:
            await sdk.close()

    response = asyncio.run(run())
    assert response.input_tokens == 20
    assert response.output_tokens == 7
    assert response.rate_limits == {"x-ratelimit-remaining-tokens": "100"}


def test_gemini_client_enforces_timeout_without_a_server_deadline(monkeypatch):
    sdk_factory = genai.Client
    stall = False

    async def respond(request):
        assert "x-server-timeout" not in request.headers
        if stall:
            await asyncio.Event().wait()
        return httpx.Response(200, json={
            "candidates": [{"content": {"role": "model", "parts": [{"text": "{}"}]}}],
            "usageMetadata": {"totalTokenCount": 10},
        })

    async def run():
        nonlocal stall
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as transport:
            def factory(*, http_options, **kwargs):
                http_options.base_url = "https://gemini.invalid"
                http_options.httpx_async_client = transport
                return sdk_factory(**kwargs, http_options=http_options)

            monkeypatch.setattr("google.genai.Client", factory)
            sdk = GeminiClient(api_key="mock", timeout=2)
            schema = Extraction.model_json_schema()
            try:
                response = await sdk.generate("mock", "Extract", "Hello", schema)
                assert response.usage == {"total_token_count": 10}

                stall = True
                sdk.timeout = 0.05
                with pytest.raises(ProviderError) as timeout:
                    await sdk.generate("mock", "Extract", "Hello", schema)
                assert timeout.value.transient
            finally:
                await sdk.close()

    asyncio.run(run())

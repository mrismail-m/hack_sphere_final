import hashlib
import hmac
import json
from types import SimpleNamespace

import httpx
import pytest

from backend.app.channels import meta
from backend.app.config import get_settings
from backend.app.domain import engine
from backend.app.pipeline.extract import TextExtraction
from backend.app.pipeline.langdetect import detect_language
from backend.app.pipeline.schemas import Extraction


@pytest.fixture
def configured_meta(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "channels", "meta")
    monkeypatch.setattr(settings, "verify_signatures", True)
    monkeypatch.setattr(settings, "meta_access_token", "mock-access-token")
    monkeypatch.setattr(settings, "meta_app_secret", "mock-app-secret")
    monkeypatch.setattr(settings, "meta_verify_token", "mock-verify-token")
    monkeypatch.setattr(settings, "meta_phone_number_id", "91001")
    monkeypatch.setattr(settings, "outbound_min_interval_ms", 0)
    return settings


def test_meta_verification_preserves_challenge(client, configured_meta):
    params = {
        "hub.mode": "subscribe", "hub.verify_token": configured_meta.meta_verify_token,
        "hub.challenge": "0012345",
    }
    response = client.get("/webhook/meta", params=params)
    assert response.status_code == 200
    assert response.text == "0012345"

    params["hub.verify_token"] = "wrong-token"
    assert client.get("/webhook/meta", params=params).status_code == 403


def signed_payload(phone_number_id, secret):
    body = json.dumps({
        "object": "whatsapp_business_account",
        "entry": [{"changes": [{"field": "messages", "value": {
            "metadata": {"phone_number_id": phone_number_id},
            "messages": [
                {"id": "mock-inbound-id", "timestamp": "1700000100", "type": "text",
                 "from": "923451234567", "text": {"body": "Two packs of fennel seeds, please."}},
                {"id": "malformed-mock-id", "timestamp": "invalid", "type": "text",
                 "from": "923451234567", "text": {"body": "Invalid timestamp."}},
            ],
        }}]}],
    }).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return body, {"X-Hub-Signature-256": f"sha256={signature}"}


def test_meta_text_round_trip_uses_real_pipeline_and_mock_graph(client, configured_meta, monkeypatch):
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
    deliveries = []

    def mock_graph(request):
        deliveries.append(request)
        return httpx.Response(200, json={"messages": [{"id": "mock-outbound-id"}]})

    def mock_http_client(**kwargs):
        return httpx.AsyncClient(transport=httpx.MockTransport(mock_graph), **kwargs)

    monkeypatch.setattr(
        meta, "httpx", SimpleNamespace(AsyncClient=mock_http_client, RequestError=httpx.RequestError)
    )
    body, headers = signed_payload(configured_meta.meta_phone_number_id, configured_meta.meta_app_secret)
    assert client.post("/webhook/meta", content=body).status_code == 401
    assert not deliveries

    wrong_body, wrong_headers = signed_payload("91002", configured_meta.meta_app_secret)
    assert client.post("/webhook/meta", content=wrong_body, headers=wrong_headers).status_code == 200
    assert not deliveries

    result = client.post("/webhook/meta", content=body, headers=headers)
    assert result.status_code == 200
    assert len(deliveries) == 1
    request = deliveries[0]
    assert request.method == "POST"
    assert request.url.host == "graph.facebook.com"
    assert request.url.path.endswith("/91001/messages")
    assert request.headers["Authorization"] == "Bearer mock-access-token"
    payload = json.loads(request.content)
    assert payload["to"] == "923451234567"
    assert payload["context"] == {"message_id": "mock-inbound-id"}
    assert payload["text"]["body"] == "Two packs of fennel seeds, please."

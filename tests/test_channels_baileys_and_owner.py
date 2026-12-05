"""Tests for Baileys adapter, SSE broadcaster, and auth-free owner API."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlmodel import Session

from backend.app.channels.base import Button, OutgoingMessage
from backend.app.channels import baileys
from backend.app.domain.contracts import DomainEvent
from backend.app.events import sse
from backend.app.main import create_app
from backend.app.models import Order
from tests.test_domain_edits import confirmed_sample


def test_baileys_webhook_accepts_text(fresh_db):
    app = create_app()
    with patch("backend.app.channels.baileys.process_inbound", new_callable=AsyncMock) as mock_proc:
        with TestClient(app) as client:
            resp = client.post(
                "/webhook/baileys",
                json={
                    "provider_msg_id": "bai-1",
                    "sender_e164": "+923001234567",
                    "type": "text",
                    "text": "2 kg basmati",
                },
            )
        assert resp.status_code == 200
        assert resp.json()["status"] == "accepted"
        assert mock_proc.await_count == 1
        msg = mock_proc.await_args.args[0]
        assert msg.channel == "baileys"
        assert msg.sender_e164 == "+923001234567"


def test_baileys_send_formats_buttons_and_posts():
    async def _run():
        msg = OutgoingMessage(
            to_e164="+923001234567",
            text="Choose brand",
            buttons=[Button("q1:a", "Tarang"), Button("q1:b", "Skip")],
        )
        fake_resp = AsyncMock()
        fake_resp.status_code = 200
        fake_resp.json = lambda: {"ok": True, "provider_msg_id": "out-1"}
        with patch("httpx.AsyncClient.post", return_value=fake_resp) as mock_post:
            res = await baileys.send_baileys(msg)
        assert res.ok is True
        assert res.provider_msg_id == "out-1"
        payload = mock_post.call_args.kwargs["json"]
        assert "1. Tarang" in payload["text"]
        assert "2. Skip" in payload["text"]

    asyncio.run(_run())


def test_owner_endpoints_without_auth(fresh_db):
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/api/owner/board").status_code == 200
        assert client.get("/api/owner/decisions").status_code == 200
        assert client.get("/api/owner/stock").status_code == 200
        assert client.get("/api/owner/summary").status_code == 200
        assert client.get("/api/owner/traces").status_code == 200
        health = client.get("/api/owner/health")
        assert health.status_code == 200
        assert health.json()["db"] == "ok"


def test_owner_fulfillment_rejects_invalid_moves_without_publishing(client, seeded_db, monkeypatch):
    customer_id, order_id = confirmed_sample(seeded_db)
    with Session(seeded_db) as db:
        draft = Order(id="ORDER-DRAFT", customer_id=customer_id, status="awaiting_confirmation", channel="sim")
        db.add(draft)
        db.commit()

    events = []
    monkeypatch.setattr("backend.app.owner.api.publish", events.append)

    assert client.post(f"/api/owner/orders/{order_id}/status", json={"status": "delivered"}).status_code == 409
    assert client.post("/api/owner/orders/ORDER-DRAFT/status", json={"status": "confirmed"}).status_code == 422
    assert client.post("/api/owner/orders/ORDER-MISSING/status", json={"status": "packed"}).status_code == 404
    assert not events
    with Session(seeded_db) as db:
        assert db.get(Order, order_id).status == "confirmed"
        assert db.get(Order, "ORDER-DRAFT").status == "awaiting_confirmation"


def test_owner_fulfillment_publishes_each_saved_status(client, seeded_db, monkeypatch):
    _, order_id = confirmed_sample(seeded_db)
    events = []
    monkeypatch.setattr("backend.app.owner.api.publish", events.append)
    steps = ("packed", "out_for_delivery", "delivered")

    for status in steps:
        response = client.post(f"/api/owner/orders/{order_id}/status", json={"status": status})
        assert response.status_code == 200
        assert response.json()["status"] == status
        with Session(seeded_db) as db:
            assert db.get(Order, order_id).status == status

    assert events == [DomainEvent("order_updated", {"order_id": order_id, "status": status}) for status in steps]


def test_sse_publish_enqueues_frame():
    async def _run():
        loop = asyncio.get_running_loop()
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=4)
        sse._subscribers.add((loop, q))
        try:
            sse.publish(DomainEvent("order_updated", {"order_id": "ORD-1"}))
            frame = q.get_nowait()
            assert "event: order_updated" in frame
            assert '"order_id": "ORD-1"' in frame
        finally:
            sse._subscribers.discard((loop, q))

    asyncio.run(_run())

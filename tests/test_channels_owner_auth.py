"""Owner routes require a valid PIN session and send minimal update events."""

import asyncio
from time import time

import bcrypt
from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.domain import engine
from backend.app.domain.contracts import DomainEvent, DomainResult
from backend.app.events.sse import publish, subscribe
from backend.app.main import app
from backend.app.models import Customer, Order
from backend.app.owner import auth


@pytest.fixture
def owner_settings(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "owner_pin_hash", bcrypt.hashpw(b"8436", bcrypt.gensalt(rounds=4)).decode())
    monkeypatch.setattr(settings, "jwt_secret", "owner-auth-test-signing-key-for-pytest-only")
    monkeypatch.setattr(settings, "public_base_url", "")
    monkeypatch.setattr(auth, "_attempts", {})
    return settings


def test_board_events_and_status_require_owner_login(owner_settings):
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9420)) as client:
        assert client.get("/api/owner/board").status_code == 401
        assert client.get("/api/events").status_code == 401
        assert client.post("/api/owner/orders/ORD-X/status", json={"status": "packed"}).status_code == 401
        assert client.post("/api/owner/login", json={"pin": "8436"},
                           headers={"Origin": "https://other.example"}).status_code == 403
        login = client.post("/api/owner/login", json={"pin": "8436"})
        assert login.status_code == 200
        cookie = login.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=strict" in cookie
        board = client.get("/api/owner/board")
        assert board.status_code == 200
        assert set(board.json()) == {"new", "needs_clarification", "packed", "delivered"}
        assert client.post("/api/owner/logout").status_code == 200
        assert client.get("/api/owner/board").status_code == 401


def test_login_is_rate_limited(owner_settings):
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9421)) as client:
        for _ in range(5):
            assert client.post("/api/owner/login", json={"pin": "1111"}).status_code == 401
        blocked = client.post("/api/owner/login", json={"pin": "8436"})
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) > 0


def test_status_action_delegates_to_domain_and_refreshes_the_board(seeded_db, owner_settings, monkeypatch):
    with Session(seeded_db) as session:
        customer = session.exec(select(Customer)).first()
        session.add(Order(id="ORDER-ACTION-TEST", customer_id=customer.id, status="confirmed", channel="sim"))
        session.commit()

    def apply_change(order_id, status, actor):
        assert actor == "owner"
        with Session(seeded_db) as session:
            order = session.get(Order, order_id)
            order.status = status
            session.add(order)
            session.commit()
        return DomainResult([], [DomainEvent("order_updated", {"order_id": order_id})], [])

    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 9422)) as client:
        assert client.post("/api/owner/login", json={"pin": "8436"}).status_code == 200
        before = client.get("/api/owner/board").json()
        assert "ORDER-ACTION-TEST" in [row["order_id"] for row in before["new"]]
        route = "/api/owner/orders/ORDER-ACTION-TEST/status"
        assert client.post(route, json={"status": "delivered"}).status_code == 409
        monkeypatch.setattr(engine, "set_order_status", apply_change)
        assert client.post(route, json={"status": "packed"}).json()["status"] == "packed"
        board = client.get("/api/owner/board").json()
        assert "ORDER-ACTION-TEST" in [row["order_id"] for row in board["packed"]]


def test_sse_stream_only_exposes_the_event_type():
    async def receive():
        stream = subscribe(int(time()) + 30)
        try:
            assert (await anext(stream)).startswith(": connected")
            publish(DomainEvent("order_updated", {"customer_name": "private"}))
            event = await asyncio.wait_for(anext(stream), timeout=1)
            assert event == 'event: shop_update\ndata: {"type": "order_updated"}\n\n'
        finally:
            await stream.aclose()

    asyncio.run(receive())

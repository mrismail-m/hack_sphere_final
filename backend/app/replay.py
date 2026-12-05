"""Replay a practice file (seed/practice/*.jsonl) through the running app's /sim chat: the full pipeline
(extraction, domain, replies), exactly as a customer would. Used by `python -m backend.app.cli replay`.

Message content comes only from the data file; nothing here knows any scenario.
"""
import csv
import json
import mimetypes
import time
from pathlib import Path
from typing import Callable

import httpx
from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.db import get_engine
from backend.app.domain import engine
from backend.app.importer.schemas import normalize_phone
from backend.app.models import Order


def _seed_phone(index: int) -> str:
    path = get_settings().path(get_settings().seed_dir) / "customers.csv"
    with path.open(encoding="utf-8-sig") as f:
        return normalize_phone(list(csv.DictReader(f))[index - 1]["phone"])


def _option_id(reply: dict, key: str) -> str | None:
    for opt in [*(reply.get("buttons") or []), *(reply.get("rows") or [])]:
        if str(opt.get("id", "")).endswith(":" + key):
            return opt["id"]
    return None


def replay(path: Path, client: httpx.Client, out: Callable[[str], None] = print, sleep: bool = True) -> int:
    """Send every step; returns the number of steps that could not be sent."""
    new_number = client.get("/sim/session").raise_for_status().json()["new_number"]
    last_reply: dict[str, dict] = {}
    last_phone = None
    problems = 0
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        step = json.loads(raw)
        if sleep and step.get("delay_s"):
            time.sleep(step["delay_s"])
        if "owner" in step:  # dashboard step; done directly so a rehearsal needs no clicking
            with Session(get_engine()) as s:
                order = s.exec(select(Order).where(Order.customer_id == engine.customer_pid(last_phone),
                                                   Order.channel != "import")
                               .order_by(Order.created_at.desc())).first()
            flags = engine.set_order_status(order.id, step["owner"], "replay").flags if order else ["NO_ORDER"]
            out(f"[{n}] owner -> {step['owner']} {order.id if order else ''} {' '.join(flags)}")
            problems += bool(flags)
            continue
        who = step["customer"]
        phone = new_number if who == "new" else _seed_phone(int(who.split(":")[1]))
        last_phone = phone
        if "tap" in step:
            option = _option_id(last_reply.get(phone, {}), step["tap"])
            if option is None:
                out(f"[{n}] no '{step['tap']}' button on the last reply")
                problems += 1
                continue
            res = client.post("/sim/inbound", json={"sender_e164": phone, "interactive_id": option})
            said = f"(tap {step['tap']})"
        elif step.get("file"):
            media = get_settings().path(get_settings().import_dir) / "media" / step["file"]
            mime = mimetypes.guess_type(media.name)[0] or "application/octet-stream"
            with media.open("rb") as f:
                res = client.post("/sim/inbound", data={"sender_e164": phone}, files={"media": (media.name, f, mime)})
            said = f"(file {step['file']})"
        else:
            res = client.post("/sim/inbound", json={"sender_e164": phone, "text": step["text"]})
            said = step["text"]
        if res.status_code != 200:
            out(f"[{n}] {said} -> HTTP {res.status_code}")
            problems += 1
            continue
        replies = res.json().get("replies") or []
        out(f"[{n}] {who}: {said}")
        for r in replies:
            buttons = " | ".join(o.get("title", "") for o in [*(r.get("buttons") or []), *(r.get("rows") or [])])
            out("     bot: " + (r.get("text") or "").replace("\n", " / ") + (f"  [{buttons}]" if buttons else ""))
        if step.get("expect"):
            out(f"     expect: {step['expect']}")
        if replies:
            last_reply[phone] = replies[-1]
    return problems

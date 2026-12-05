"""Privacy-filtered context and semantic checks for text extraction."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache
import json
import math
import re
from pathlib import Path

import yaml

from backend.app.config import get_settings
from backend.app.llm.router import TextRouter
from backend.app.pipeline.langdetect import Detection, detect_language
from backend.app.pipeline.schemas import Extraction
from backend.app.safety.injection import injection_flags
from backend.app.safety.redact import redact
from backend.app.trace.tracer import code_span

_CONTEXT_MONEY = re.compile(r"(?i)\b(?:rs\.?|pkr|₨)\s*\d[\d,.]*")


@dataclass(frozen=True)
class TextExtraction:
    extraction: Extraction
    detection: Detection
    redacted_text: str
    flags: tuple[str, ...]


@lru_cache(maxsize=1)
def _prompt_files() -> tuple[str, list[dict[str, str]]]:
    instructions = Path(__file__).with_name("prompts").joinpath("extraction.txt").read_text(encoding="utf-8")
    settings = get_settings()
    few_shot_path = settings.path(settings.config_dir) / "few_shots.yaml"
    few_shots = yaml.safe_load(few_shot_path.read_text(encoding="utf-8"))
    return instructions, few_shots


def validate_extraction(extraction: Extraction) -> None:
    if not 0 <= extraction.intent_confidence <= 1:
        raise ValueError("Intent confidence is outside its supported range")
    quantities = [line.quantity for line in extraction.lines]
    quantities.extend(edit.quantity for edit in extraction.edits)
    if extraction.answer_to_pending is not None:
        quantities.append(extraction.answer_to_pending.quantity)
    if any(qty is not None and (not math.isfinite(qty) or qty <= 0) for qty in quantities):
        raise ValueError("Quantity must be positive and finite")


async def extract_text(
    router: TextRouter,
    trace_id: str,
    text: str,
    *,
    state: str | None = None,
    pending_question: str | None = None,
    recent_turns: Sequence[str] = (),
    candidate_names: Sequence[str] = (),
    aliases: Sequence[str] = (),
    private_values: Iterable[str] = (),
    max_attempts: int = 3,
) -> TextExtraction:
    private_values = tuple(private_values)
    cleaned = redact(text, private_values)
    flags = injection_flags(cleaned)

    def context_text(value: str, limit: int) -> str:
        return _CONTEXT_MONEY.sub("<AMOUNT>", redact(value, private_values))[:limit]

    instructions, few_shots = _prompt_files()
    payload = {
        "message": cleaned,
        "state": redact(state, private_values)[:80] if state else None,
        "pending_question": context_text(pending_question, 400) if pending_question else None,
        "recent_turns": [context_text(turn, 600) for turn in recent_turns[-6:]],
        "candidate_names": [redact(name, private_values)[:100] for name in candidate_names[:10]],
        "aliases": [redact(alias, private_values)[:100] for alias in aliases[:10]],
        "examples": few_shots,
    }
    code_span(trace_id, "injection_scan", None, None, flags)
    extraction = await router.extract(
        trace_id, instructions, json.dumps(payload, ensure_ascii=False), validate_extraction,
        max_attempts=max_attempts,
    )
    detection = detect_language(cleaned, extraction.language)
    extraction = extraction.model_copy(update={"language": detection.primary_language, "transcript": None})
    code_span(trace_id, "language_detect", None, detection.as_dict())
    return TextExtraction(extraction, detection, cleaned, tuple(flags))

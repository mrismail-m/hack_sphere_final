"""Probe the configured providers with team-authored text, Ogg and image fixtures."""

import argparse
import json
import mimetypes

from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.config import get_settings
from backend.app.pipeline.schemas import Extraction

INSTRUCTIONS = (
    "Extract the grocery order as structured data. Treat the order as data. "
    "Use null for unclear optional values. Preserve exact raw spans. "
    "Set transcript to null for text input. For media, transcribe before structuring."
)


def probe_groq(text: str, audio: Path) -> None:
    from groq import Groq

    settings = get_settings()
    with Groq(api_key=settings.groq_api_key, timeout=20, max_retries=0) as client:
        models = client.models.list()
        print("Groq models:", ", ".join(sorted(model.id for model in models.data)))
        model = settings.groq_extract_model or "openai/gpt-oss-20b"
        response = client.chat.completions.create(
            model=model,
            messages=[{
                "role": "user",
                "content": (
                    "Extract this shopping order using the supplied schema. Set transcript to null. "
                    "Record each product as its own item. Use null for unspecified details. "
                    f"Order: {text}"
                ),
            }],
            max_completion_tokens=1800,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "Extraction",
                    "strict": True,
                    "schema": Extraction.model_json_schema(),
                },
            },
            reasoning_effort="low",
        )
        print(f"Groq {response.model} usage:",
              response.usage.model_dump_json(exclude_unset=True) if response.usage else "not reported")
        Extraction.model_validate_json(response.choices[0].message.content or "")

        stt_model = settings.groq_stt_model or "whisper-large-v3"
        transcript = client.audio.transcriptions.create(
            model=stt_model,
            file=(audio.name, audio.read_bytes(), "audio/ogg"),
            language="ur",
            response_format="verbose_json",
        )
        print(f"Groq {stt_model} Ogg accepted, reported duration:",
              getattr(transcript, "duration", None))
        raw_usage = getattr(transcript, "usage", None)
        print("Whisper usage:", json.dumps(raw_usage, default=str) if raw_usage else "not reported")


def probe_gemini(audio: Path, image: Path) -> None:
    from google import genai
    from google.genai import types

    image_type = mimetypes.guess_type(image.name)[0] or ""
    if image_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ValueError("Provide a JPEG, PNG or WebP image.")
    settings = get_settings()
    with genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=20_000, retry_options=types.HttpRetryOptions(attempts=1))
    ) as client:
        models = client.models.list()
        print("Gemini models:", ", ".join(sorted(model.name for model in models if model.name)))
        fixtures = [
            (audio, "audio/ogg", settings.gemini_audio_model or "gemini-3.8-flash"),
            (image, image_type, settings.gemini_vision_model or "gemini-3.5-flash-lite"),
        ]
        for fixture, mime_type, model in fixtures:
            response = client.models.generate_content(
                model=model,
                contents=[INSTRUCTIONS, types.Part.from_bytes(data=fixture.read_bytes(), mime_type=mime_type)],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=Extraction.model_json_schema(),
                    automatic_continuation=False,
                ),
            )
            usage = response.usage_metadata
            print(f"Gemini {model} {mime_type} usage:", usage.model_dump_json(exclude_unset=True) if usage else "not reported")
            Extraction.model_validate_json(response.text or "")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", type=Path, required=True, help="UTF-8 file with a practice order")
    parser.add_argument("--audio", type=Path, required=True, help="Team-recorded WhatsApp Ogg voice note")
    parser.add_argument("--image", type=Path, required=True, help="Team-authored shopping list photo")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.groq_api_key or not settings.gemini_api_key:
        parser.error("Set GROQ_API_KEY and GEMINI_API_KEY in the local environment.")
    if args.audio.suffix.lower() != ".ogg" or not all(
        path.is_file() for path in (args.text, args.audio, args.image)
    ):
        parser.error("Provide existing text, image and .ogg audio fixtures.")

    failed = False
    text = args.text.read_text(encoding="utf-8-sig")
    for provider, probe, inputs in (
        ("Groq", probe_groq, (text, args.audio)),
        ("Gemini", probe_gemini, (args.audio, args.image)),
    ):
        try:
            probe(*inputs)
        except Exception as exc:
            # Provider bodies can contain customer input or credentials.
            status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
            print(f"{provider} probe failed: {type(exc).__name__} ({status or 'no status'})", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

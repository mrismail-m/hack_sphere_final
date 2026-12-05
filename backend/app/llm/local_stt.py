"""Optional, locally cached faster-whisper speech recognition."""

from functools import lru_cache
from io import BytesIO
from threading import Lock

from backend.app.config import get_settings

_model_lock = Lock()


@lru_cache(maxsize=1)
def _model(name: str, compute: str):
    from faster_whisper import WhisperModel

    return WhisperModel(name, device="cpu", compute_type=compute, local_files_only=True)


def transcribe_local(audio: bytes, vocabulary: str) -> str:
    settings = get_settings()
    with _model_lock:
        model = _model(settings.local_stt_model, settings.local_stt_compute)
        segments, _ = model.transcribe(BytesIO(audio), language="ur", vad_filter=True,
                                       initial_prompt=vocabulary or None)
        return " ".join(segment.text.strip() for segment in segments).strip()

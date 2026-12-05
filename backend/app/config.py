"""App settings: `.env` via pydantic-settings, tunables via `config/*.yaml` (arch §17.1)."""
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_env: str = "dev"
    port: int = 8000
    public_base_url: str = ""
    timezone: str = "Asia/Karachi"
    shop_name: str = "Kiryana Store"
    log_level: str = "INFO"
    demo_admin_enabled: bool = False

    # Paths (relative paths resolve against the repo root)
    db_path: Path = Path("data/app.db")
    data_dir: Path = Path("data")
    outputs_dir: Path = Path("outputs")
    logs_dir: Path = Path("logs")
    seed_dir: Path = Path("seed")
    import_dir: Path = Path("inputs")
    config_dir: Path = Path("config")

    # Channels
    channels: str = "meta,sim,baileys"
    baileys_bridge_url: str = "http://127.0.0.1:3001"
    verify_signatures: bool = True
    outbound_min_interval_ms: int = 1000
    interactive_messages: bool = True

    # Conversation
    max_clarifications: int = 3
    context_turns: int = 6
    llm_temperature: float = 0.1
    reply_validator_laps: int = 3
    phrasing_enabled: bool = False

    # Meta
    meta_access_token: str = ""
    meta_phone_number_id: str = ""
    meta_waba_id: str = ""
    meta_app_secret: str = ""
    meta_verify_token: str = ""
    graph_api_version: str = "v25.0"
    media_host_allowlist: str = ""

    # Twilio
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_from: str = ""

    # Models
    gemini_api_key: str = ""
    groq_api_key: str = ""
    gemini_audio_model: str = ""
    gemini_vision_model: str = ""
    gemini_text_model: str = ""
    groq_extract_model: str = ""
    groq_extract_fallback_model: str = ""
    groq_stt_model: str = ""
    groq_vision_model: str = ""
    llm_timeout_s: float = 5
    media_llm_timeout_s: float = 8
    extraction_cache: bool = True

    # Local STT
    local_stt_enabled: bool = False
    local_stt_model: str = "small"
    local_stt_compute: str = "int8"

    # Safety
    prompt_guard_enabled: bool = False
    gemini_safety_jailbreak: str = "block_medium_and_above"
    phone_pepper: str = ""
    owner_pin_hash: str = ""
    jwt_secret: str = ""
    jwt_ttl_h: int = 8
    retention_days: int = 30
    media_retention_h: int = 24

    # Outputs / pricing knobs
    pdf_engine: str = "playwright"
    urdu_font: str = "NotoNastaliqUrdu"
    urdu_font_fallback: str = "NotoNaskhArabic"
    invoice_langs: str = "en,ur"
    round_line_to: int = 100  # D-028: paisa
    ser_grams: int = 1000  # D-029
    bulk_scope: str = "sku_total"  # D-012

    # Optional external tracing
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = ""
    tracing_external: bool = False

    def path(self, p: Path) -> Path:
        return p if p.is_absolute() else REPO_ROOT / p

    @property
    def db_file(self) -> Path:
        return self.path(self.db_path)

    @property
    def runtime_dirs(self) -> list[Path]:
        return [self.path(p) for p in (self.data_dir, self.outputs_dir, self.logs_dir)]


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def load_yaml(name: str) -> dict[str, Any]:
    """Read `config/<name>.yaml`. Runtime overrides from the `settings` table are applied by callers."""
    path = get_settings().path(get_settings().config_dir) / f"{name}.yaml"
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def thresholds() -> dict[str, Any]:
    return load_yaml("thresholds")


def units() -> dict[str, Any]:
    return load_yaml("units")

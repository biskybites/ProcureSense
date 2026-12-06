"""Settings, read from environment variables (and a local .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# src/procuresense/core/config.py -> repo root is 3 levels above this folder
ROOT = Path(__file__).resolve().parents[3]


def _text(name: str, default: str = "") -> str:
    v = os.environ.get(name)
    return default if v is None or v.strip() == "" else v.strip()


def _flag(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or v.strip() == "":
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


def _num(name: str, default, cast=float):
    v = os.environ.get(name)
    if v is None or v.strip() == "":
        return default
    try:
        return cast(v)
    except ValueError:
        raise ValueError(f"{name} must be a number, got {v!r}") from None


def _path(name: str, default: str) -> Path:
    p = Path(_text(name, default))
    return p if p.is_absolute() else ROOT / p


@dataclass(frozen=True)
class Settings:
    llm_provider: str          # "anthropic" or "openai_compatible"
    model: str
    anthropic_api_key: str
    llm_base_url: str
    llm_api_key: str
    send_temperature: bool
    max_retries: int
    use_cache: bool
    cache_dir: Path
    price_in_per_mtok: float
    price_out_per_mtok: float
    data_dir: Path
    out_dir: Path
    review_threshold: float
    quote_match_min: int


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env")  # does not override variables already set
    return Settings(
        llm_provider=_text("LLM_PROVIDER", "anthropic"),
        model=_text("PROCURESENSE_MODEL"),
        anthropic_api_key=_text("ANTHROPIC_API_KEY"),
        llm_base_url=_text("LLM_BASE_URL"),
        llm_api_key=_text("LLM_API_KEY"),
        send_temperature=_flag("LLM_SEND_TEMPERATURE", True),
        max_retries=_num("LLM_MAX_RETRIES", 2, int),
        use_cache=_flag("LLM_USE_CACHE", True),
        cache_dir=_path("LLM_CACHE_DIR", ".cache/llm"),
        price_in_per_mtok=_num("PRICE_IN_PER_MTOK", 0.0),
        price_out_per_mtok=_num("PRICE_OUT_PER_MTOK", 0.0),
        data_dir=_path("DATA_DIR", "data"),
        out_dir=_path("OUT_DIR", "out"),
        review_threshold=_num("REVIEW_THRESHOLD", 0.6),
        quote_match_min=_num("QUOTE_MATCH_MIN", 92, int),
    )
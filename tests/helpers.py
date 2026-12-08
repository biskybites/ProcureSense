"""Test helpers: a scripted model that answers by looking at the prompt (no API key, no network)."""
import json
import re
from dataclasses import replace
from pathlib import Path

from procuresense.core.config import load_settings
from procuresense.core.llm import LLM, RawResponse
from procuresense.core.runlog import RunLog


def make_settings(data_dir, model="fake-model"):
    return replace(load_settings(), data_dir=Path(data_dir).resolve(), use_cache=False, model=model)


def infer_purpose(user: str) -> str:
    if user.startswith("Read this RFQ"):
        return "extract_rfq"
    m = re.match(r"Vendor (\S+?)\. Document id", user)
    if m:
        return f"extract_bid:{m.group(1)}"
    if user.startswith("These lines of a vendor bid"):
        return "guard:"
    if user.startswith("Extract every ATOMIC"):
        return "extract_spec"
    if user.startswith("Extract every stated characteristic"):
        return "extract_submittal"
    if user.startswith("For each requirement below"):
        return "match"
    return "unknown"


class DispatchBackend:
    def __init__(self, fn):
        self.fn = fn

    def generate(self, *, system, user, temperature, max_tokens):
        return RawResponse(json.dumps(self.fn(infer_purpose(user), user)), 10, 5)


def fake_llm(fn, settings):
    """fn(purpose, prompt_text) -> dict (the JSON the 'model' would return)."""
    return LLM(settings, RunLog(), DispatchBackend(fn))

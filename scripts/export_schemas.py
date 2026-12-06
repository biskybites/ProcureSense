"""Export JSON Schema files for the shared contracts.

Run from the repo root:  python scripts/export_schemas.py
Re-run whenever core/models.py changes, then commit the schemas/ folder.
"""
import json
from pathlib import Path

from procuresense.core.models import Envelope

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "schemas"


def build_schema() -> dict:
    return Envelope.model_json_schema()


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    path = OUT_DIR / "envelope.schema.json"
    path.write_text(
        json.dumps(build_schema(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
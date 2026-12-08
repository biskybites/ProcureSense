"""Fails if a file under data/ is not mentioned in docs/data_provenance.md (by its folder or file name)."""
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
doc = (root / "docs" / "data_provenance.md").read_text()
missing = [str(p.relative_to(root)) for p in (root / "data").rglob("*") if p.is_file() and p.name != "README.md"
           and p.name not in doc and f"{p.parent.name}/*" not in doc and p.suffix not in (".pyc",)
           and not any(tok in doc for tok in (p.name.rsplit('.', 1)[0] + "*",))]
if missing:
    print("NOT IN docs/data_provenance.md:", *missing, sep="\n  "); sys.exit(1)
print("provenance ok")

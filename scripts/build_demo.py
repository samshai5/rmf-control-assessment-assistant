"""Copy the package and demo inputs into docs/ so GitHub Pages can run the tool in the browser.

Run from the repo root after changing anything in src/ or examples/:
    python scripts/build_demo.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent.parent
docs = root / "docs"
pkg_out = docs / "rmf_assistant"
if pkg_out.exists():
    shutil.rmtree(pkg_out)
pkg_out.mkdir(parents=True)

files = sorted(p.name for p in (root / "src" / "rmf_assistant").glob("*.py"))
for name in files:
    shutil.copy(root / "src" / "rmf_assistant" / name, pkg_out / name)

(docs / "demo").mkdir(exist_ok=True)
for name in ("demo_catalog.json", "demo_baseline.json", "sample_ssp.md"):
    shutil.copy(root / "examples" / name, docs / "demo" / name)

(docs / "manifest.json").write_text(json.dumps({"package_files": files}, indent=2), encoding="utf-8")
(docs / ".nojekyll").write_text("", encoding="utf-8")
print(f"Copied {len(files)} modules and demo inputs into {docs}")

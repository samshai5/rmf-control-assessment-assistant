"""Download NIST's SP 800-53 Rev 5 OSCAL catalog and baseline profiles into data/.

Run this on a machine with internet access:

    python scripts/fetch_nist_data.py

The URLs below point at NIST's public ``usnistgov/oscal-content`` repository.
If NIST reorganizes the repo and a download 404s, browse
https://github.com/usnistgov/oscal-content/tree/main/nist.gov/SP800-53/rev5/json
and update BASE / FILES.
"""

from __future__ import annotations

import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json"
FILES = [
    "NIST_SP-800-53_rev5_catalog.json",
    "NIST_SP-800-53_rev5_LOW-baseline_profile.json",
    "NIST_SP-800-53_rev5_MODERATE-baseline_profile.json",
    "NIST_SP-800-53_rev5_HIGH-baseline_profile.json",
]


def main() -> int:
    dest = Path(__file__).resolve().parent.parent / "data"
    dest.mkdir(exist_ok=True)
    failures = 0
    for name in FILES:
        url = f"{BASE}/{name}"
        target = dest / name
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                target.write_bytes(resp.read())
            print(f"ok    {name} ({target.stat().st_size // 1024} KB)")
        except (urllib.error.URLError, TimeoutError) as exc:
            failures += 1
            print(f"FAIL  {name}: {exc}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

# data/

NIST's OSCAL content is **not** committed to this repo (it's large and re-creatable).
Download it once:

```bash
python scripts/fetch_nist_data.py
```

That saves, from NIST's public `usnistgov/oscal-content` repository:

- `NIST_SP-800-53_rev5_catalog.json` — the full control catalog
- `NIST_SP-800-53_rev5_{LOW,MODERATE,HIGH}-baseline_profile.json` — baseline control selections

Then try it:

```bash
rmf summary --baseline data/NIST_SP-800-53_rev5_MODERATE-baseline_profile.json
rmf show AC-2
```

Only public NIST data and fictional systems are used anywhere in this project.

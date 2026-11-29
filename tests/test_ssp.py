from datetime import date
from pathlib import Path

from rmf_assistant.ssp import normalize_status, parse_ssp, load_ssp

EXAMPLES = Path(__file__).parent.parent / "examples"


def test_normalize_status():
    assert normalize_status("Implemented") == "implemented"
    assert normalize_status("Partially Implemented") == "partial"
    assert normalize_status("  N/A ") == "not-applicable"
    assert normalize_status("In progress") is None
    assert normalize_status(None) is None


def test_parse_header_and_controls():
    ssp = parse_ssp(
        "# System Security Plan: Demo Sys\n"
        "- Impact level: Moderate\n"
        "- Last reviewed: 2026-09-15\n\n"
        "## AC-2(1) Automated Accounts\n"
        "- Status: planned\n"
        "- Responsible role: IAM Lead\n"
        "- Evidence: EV-1 (design); EV-2\n"
        "- Evidence date: 2026-03-01\n\n"
        "Para one.\n\nPara two.\n"
    )
    assert ssp.system_name == "Demo Sys"
    assert ssp.impact_level == "Moderate"
    assert ssp.last_reviewed == date(2026, 9, 15)
    entry = ssp.get("AC-2(1)")          # any spelling works for lookup
    assert entry is not None and entry.control_id == "ac-2.1"
    assert entry.status == "planned"
    assert entry.responsible_role == "IAM Lead"
    assert entry.evidence == ["EV-1 (design)", "EV-2"]
    assert entry.evidence_date == date(2026, 3, 1)
    assert entry.statement == "Para one.\nPara two."


def test_bad_date_and_other_sections_and_duplicates():
    ssp = parse_ssp(
        "## AC-1 One\n- Evidence date: sometime in march\n\nfirst\n"
        "## Notes\nnot part of AC-1\n"
        "## AC-1 One again\nsecond\n"
    )
    assert ssp.controls["ac-1"].evidence_date is None
    assert ssp.controls["ac-1"].statement == "first"
    assert ssp.duplicates == ["ac-1"]


def test_load_example_ssp():
    ssp = load_ssp(EXAMPLES / "sample_ssp.md")
    assert ssp.system_name == "Riverbend Benefits Portal (FICTIONAL)"
    assert ssp.impact_level == "Moderate"
    assert "ac-99" in ssp.controls and "ia-2.1" not in ssp.controls

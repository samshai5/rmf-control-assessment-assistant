from datetime import date
from pathlib import Path

from rmf_assistant import load_baseline, load_catalog
from rmf_assistant.rules import RuleContext, run_rules
from rmf_assistant.ssp import load_ssp, parse_ssp

EXAMPLES = Path(__file__).parent.parent / "examples"
AS_OF = date(2026, 11, 25)


def _example_findings():
    catalog = load_catalog(EXAMPLES / "demo_catalog.json")
    ssp = load_ssp(EXAMPLES / "sample_ssp.md")
    baseline = load_baseline(EXAMPLES / "demo_baseline.json")
    ctx = RuleContext(catalog, ssp, baseline.control_ids, AS_OF)
    return run_rules(ctx)


def _hits(findings):
    return {(f.control_id, f.rule_id) for f in findings}


def test_example_ssp_flaws_are_found():
    hits = _hits(_example_findings())
    expected = {
        ("au-6", "R001"), ("ia-2.1", "R001"), ("sc-7", "R001"),   # missing sections
        ("ac-3", "R005"),                                         # implemented, no evidence
        ("ac-2.1", "R004"),                                       # no responsible role
        ("ac-2", "R006"),                                         # stale evidence
        ("ac-17", "R003"), ("ac-17", "R007"),                     # bad status + placeholder
        ("ac-6", "R008"),                                         # thin statement
        ("ia-5", "R010"),                                         # N/A without justification
        ("ac-99", "R009"),                                        # control not in catalog
    }
    assert expected <= hits


def test_clean_controls_have_no_findings():
    hits = _hits(_example_findings())
    for clean in ("ac-1", "ia-2", "au-2"):
        assert not [h for h in hits if h[0] == clean], clean


def test_findings_sorted_high_first():
    ranks = {"high": 3, "medium": 2, "low": 1}
    sev = [ranks[f.severity] for f in _example_findings()]
    assert sev == sorted(sev, reverse=True)


def test_stale_threshold_is_configurable():
    catalog = load_catalog(EXAMPLES / "demo_catalog.json")
    ssp = load_ssp(EXAMPLES / "sample_ssp.md")
    ids = load_baseline(EXAMPLES / "demo_baseline.json").control_ids
    strict = run_rules(RuleContext(catalog, ssp, ids, AS_OF, stale_days=30))
    lenient = run_rules(RuleContext(catalog, ssp, ids, AS_OF, stale_days=1000))
    assert len([f for f in strict if f.rule_id == "R006"]) > len([f for f in lenient if f.rule_id == "R006"])
    assert not [f for f in lenient if f.rule_id == "R006" and "days old" in f.message]


def test_empty_statement_and_no_status():
    catalog = load_catalog(EXAMPLES / "demo_catalog.json")
    ssp = parse_ssp("## AC-1 Policy\n- Responsible role: ISSO\n")
    findings = run_rules(RuleContext(catalog, ssp, ["ac-1"], AS_OF))
    assert {"R002", "R003"} <= {f.rule_id for f in findings}


def test_duplicate_sections_flagged():
    catalog = load_catalog(EXAMPLES / "demo_catalog.json")
    ssp = parse_ssp("## AC-1\nfirst\n## AC-1\nsecond\n")
    findings = run_rules(RuleContext(catalog, ssp, ["ac-1"], AS_OF))
    assert "R011" in {f.rule_id for f in findings}

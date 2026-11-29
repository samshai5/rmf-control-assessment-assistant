import csv
from datetime import date
from pathlib import Path

from rmf_assistant import load_baseline, load_catalog
from rmf_assistant.analysis import MockAnalyzer
from rmf_assistant.assess import assess
from rmf_assistant.cli import main
from rmf_assistant.report import render_report
from rmf_assistant.ssp import load_ssp, parse_ssp

EXAMPLES = Path(__file__).parent.parent / "examples"
AS_OF = date(2026, 11, 25)


def _run():
    catalog = load_catalog(EXAMPLES / "demo_catalog.json")
    ssp = load_ssp(EXAMPLES / "sample_ssp.md")
    ids = load_baseline(EXAMPLES / "demo_baseline.json").control_ids
    return assess(catalog, ssp, ids, MockAnalyzer(), AS_OF)


def test_family_stats_and_totals():
    result = _run()
    stats = {s.family_id: s for s in result.family_stats}
    assert result.total_controls == 12
    assert (stats["ac"].total, stats["ac"].implemented, stats["ac"].partial, stats["ac"].invalid) == (6, 4, 1, 1)
    assert stats["au"].planned == 1 and stats["au"].missing == 1
    assert stats["sc"].missing == 1 and stats["sc"].percent_implemented == 0.0
    assert sum(s.implemented for s in result.family_stats) == 5
    assert result.percent_implemented == 41.7


def test_poam_one_row_per_control_sorted_and_dated():
    result = _run()
    poam = result.poam
    controls = [p.control_id for p in poam]
    assert len(controls) == len(set(controls))
    assert [p.poam_id for p in poam] == [f"POAM-{i:03d}" for i in range(1, len(poam) + 1)]
    assert poam[0].severity == "high"
    by_id = {p.control_id: p for p in poam}
    assert by_id["ac-3"].scheduled_completion == date(2026, 12, 25)     # high: +30 days
    assert by_id["ac-2"].scheduled_completion == date(2027, 2, 23)      # medium: +90 days
    assert by_id["ac-3"].point_of_contact == "System Owner"
    assert by_id["au-6"].point_of_contact == "Unassigned"
    assert "ac-1" not in by_id and "ia-2" not in by_id                   # clean controls
    # a weak statement with no rule finding still lands on the POA&M via the analyzer verdict
    assert by_id["ac-6"].severity in ("medium", "low")
    assert "Suggested wording" in by_id["ac-6"].remediation


def test_report_html_is_escaped_and_complete():
    html = render_report(_run())
    assert "Riverbend Benefits Portal" in html and "Status by control family" in html
    assert "POAM-001" in html and "AC-2(1)" in html
    ssp = parse_ssp("# System Security Plan: <script>alert(1)</script>\n## AC-1\n- Status: implemented\n")
    catalog = load_catalog(EXAMPLES / "demo_catalog.json")
    evil = assess(catalog, ssp, ["ac-1"], MockAnalyzer(), AS_OF)
    assert "<script>alert(1)</script>" not in render_report(evil)


def test_assess_cli_writes_outputs(tmp_path, capsys):
    out = tmp_path / "out"
    code = main(["--catalog", str(EXAMPLES / "demo_catalog.json"), "assess", str(EXAMPLES / "sample_ssp.md"),
                 "--baseline", str(EXAMPLES / "demo_baseline.json"), "--out-dir", str(out), "--as-of", "2026-11-25"])
    assert code == 0
    text = capsys.readouterr().out
    assert "12 controls in scope" in text and "analyzer: mock" in text
    rows = list(csv.DictReader((out / "poam.csv").open(encoding="utf-8-sig")))
    assert rows[0]["POAM ID"] == "POAM-001" and rows[0]["Status"] == "Open"
    assert (out / "report.html").read_text(encoding="utf-8").startswith("<!doctype html>")
    assert (out / "findings.csv").exists()


def test_assess_cli_anthropic_without_key_fails_cleanly(tmp_path, capsys):
    import os
    saved = os.environ.pop("ANTHROPIC_API_KEY", None)
    try:
        code = main(["--catalog", str(EXAMPLES / "demo_catalog.json"), "assess", str(EXAMPLES / "sample_ssp.md"),
                     "--baseline", str(EXAMPLES / "demo_baseline.json"), "--analyzer", "anthropic",
                     "--out-dir", str(tmp_path)])
    finally:
        if saved is not None:
            os.environ["ANTHROPIC_API_KEY"] = saved
    assert code == 1 and "ANTHROPIC_API_KEY" in capsys.readouterr().err

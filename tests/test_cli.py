import csv
from pathlib import Path

from rmf_assistant.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
CATALOG = str(FIXTURES / "sample_catalog.json")
BASELINE = str(FIXTURES / "sample_baseline_profile.json")


def test_summary_with_baseline(capsys):
    assert main(["--catalog", CATALOG, "summary", "--baseline", BASELINE]) == 0
    out = capsys.readouterr().out
    assert "8 controls/enhancements, 7 not withdrawn" in out
    assert "7 found in catalog, 1 missing" in out
    assert "sc-7" in out


def test_show_control(capsys):
    assert main(["--catalog", CATALOG, "show", "AC-2(1)"]) == 0
    out = capsys.readouterr().out
    assert "AC-2(1)" in out and "automated mechanisms" in out


def test_show_unknown_control_returns_error(capsys):
    assert main(["--catalog", CATALOG, "show", "SC-7"]) == 1
    assert "not in this catalog" in capsys.readouterr().err


def test_missing_catalog_returns_error(capsys, tmp_path):
    assert main(["--catalog", str(tmp_path / "nope.json"), "summary"]) == 1
    assert "data/README.md" in capsys.readouterr().err


def test_export_baseline_csv(tmp_path):
    out = tmp_path / "controls.csv"
    assert main(["--catalog", CATALOG, "export", "--baseline", BASELINE, "--out", str(out)]) == 0
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [r["id"] for r in rows] == ["ac-1", "ac-2", "ac-2.1", "ac-3", "au-2", "ia-2", "ia-2.1"]
    assert rows[0]["label"] == "AC-1"

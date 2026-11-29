import json
from pathlib import Path

import pytest

from rmf_assistant import OSCALError, load_baseline, load_catalog, parse_catalog

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(FIXTURES / "sample_catalog.json")


def test_metadata_and_counts(catalog):
    assert catalog.version == "test-1"
    assert catalog.oscal_version == "1.1.2"
    assert [f.id for f in catalog.families] == ["ac", "au", "ia"]
    # ac-1, ac-2, ac-2.1, ac-3, ac-13, au-2, ia-2, ia-2.1
    assert len(catalog) == 8


def test_lookup_accepts_common_spellings(catalog):
    assert catalog.get("AC-2(1)").id == "ac-2.1"
    assert catalog.get("ac-2.1").title == "Automated System Account Management"
    assert "IA-2(1)" in catalog
    assert "SC-7" not in catalog
    assert "not-a-control" not in catalog


def test_missing_control_raises_keyerror(catalog):
    with pytest.raises(KeyError):
        catalog.get("SC-7")


def test_enhancement_relationships(catalog):
    parent = catalog.get("ac-2")
    child = catalog.get("ac-2.1")
    assert parent.enhancements == ["ac-2.1"]
    assert child.parent_id == "ac-2"
    assert child.is_enhancement and not parent.is_enhancement
    assert child.family_id == "ac"
    assert child.label == "AC-2(1)"


def test_withdrawn_controls(catalog):
    assert catalog.get("ac-13").withdrawn is True
    assert catalog.get("ac-3").withdrawn is False
    assert "ac-13" not in [c.id for c in catalog.active()]
    assert len(catalog.active()) == len(catalog) - 1


def test_statement_flattening_keeps_item_labels_and_nesting(catalog):
    lines = catalog.get("ac-1").statement.splitlines()
    assert lines[0] == "Access control policy and procedures:"
    assert lines[1].startswith("  a. Develop, document, and disseminate")
    assert lines[2].startswith("    1. ")
    assert lines[3].startswith("  b. Review and update")


def test_parameter_resolution(catalog):
    ac1 = catalog.get("ac-1")
    assert "[Assignment: organization-defined personnel or roles]" in ac1.statement
    assert (
        "[Selection (one or more): organization-level; "
        "mission/business process-level; system-level]" in ac1.statement
    )
    assert "{{" not in ac1.statement
    # Parameters with fixed values render as the value.
    assert "Review the list quarterly." in catalog.get("au-2").statement
    assert ac1.params["ac-1_prm_3"] == "[Assignment: frequency]"


def test_markdown_links_become_plain_text(catalog):
    guidance = catalog.get("ac-1").guidance
    assert "NIST SP 800-12" in guidance
    assert "](" not in guidance


def test_objectives_captured(catalog):
    assert catalog.get("ac-1").objectives == [
        "Determine that access control policy is developed, documented, and disseminated."
    ]


def test_family_search_and_select(catalog):
    assert [c.id for c in catalog.in_family("AC")] == ["ac-1", "ac-2", "ac-2.1", "ac-3", "ac-13"]
    found, missing = catalog.select(["AC-3", "SC-7", "nonsense", "ia-2(1)"])
    assert [c.id for c in found] == ["ac-3", "ia-2.1"]
    assert missing == ["SC-7", "nonsense"]
    assert [c.id for c in catalog.search("multi-factor")] == ["ia-2.1"]


def test_unknown_param_reference_is_left_readable():
    doc = {
        "catalog": {
            "metadata": {"title": "t"},
            "groups": [{"id": "ac", "title": "AC", "controls": [{
                "id": "ac-9", "title": "X",
                "parts": [{"name": "statement", "prose": "Do {{ insert: param, ac-9_prm_9 }}."}],
            }]}],
        }
    }
    assert parse_catalog(doc).get("ac-9").statement == "Do [ac-9_prm_9]."


def test_enhancement_inherits_parent_params():
    doc = {
        "catalog": {
            "metadata": {"title": "t"},
            "groups": [{"id": "ac", "title": "AC", "controls": [{
                "id": "ac-5", "title": "Parent",
                "params": [{"id": "ac-5_prm_1", "label": "shared value"}],
                "controls": [{
                    "id": "ac-5.1", "title": "Child",
                    "parts": [{"name": "statement", "prose": "Use {{ insert: param, ac-5_prm_1 }}."}],
                }],
            }]}],
        }
    }
    assert parse_catalog(doc).get("ac-5.1").statement == "Use [Assignment: shared value]."


@pytest.mark.parametrize(
    "doc",
    [
        {},
        {"profile": {}},
        {"catalog": "nope"},
        {"catalog": {"metadata": {"title": "empty"}, "groups": []}},
    ],
)
def test_bad_documents_raise_oscalerror(doc):
    with pytest.raises(OSCALError):
        parse_catalog(doc)


def test_invalid_json_and_missing_file(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(OSCALError):
        load_catalog(bad)
    with pytest.raises(FileNotFoundError):
        load_catalog(tmp_path / "missing.json")


def test_baseline_profile_and_selection(catalog):
    baseline = load_baseline(FIXTURES / "sample_baseline_profile.json")
    assert len(baseline) == 8
    assert "AC-2(1)" in baseline
    assert baseline.families() == ["ac", "au", "ia", "sc"]
    found, missing = catalog.select(baseline.control_ids)
    assert len(found) == 7
    assert missing == ["sc-7"]


def test_baseline_exclude_controls():
    doc = {"profile": {"metadata": {"title": "p"}, "imports": [{
        "href": "x",
        "include-controls": [{"with-ids": ["ac-1", "ac-2"]}],
        "exclude-controls": [{"with-ids": ["ac-2"]}],
    }]}}
    from rmf_assistant import parse_baseline
    assert parse_baseline(doc).control_ids == ["ac-1"]


def test_baseline_rejects_non_profile():
    from rmf_assistant import parse_baseline
    with pytest.raises(OSCALError):
        parse_baseline({"catalog": {}})

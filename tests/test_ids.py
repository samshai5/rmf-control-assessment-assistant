import pytest

from rmf_assistant.ids import family_of, label_from_id, normalize_control_id


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("AC-2", "ac-2"),
        ("ac-2", "ac-2"),
        ("AC-2(1)", "ac-2.1"),
        ("AC-2 (1)", "ac-2.1"),
        ("ac-2.1", "ac-2.1"),
        ("ac-02", "ac-2"),
        ("ac-02.01", "ac-2.1"),
        ("  SC-7(12) ", "sc-7.12"),
    ],
)
def test_normalize(raw, expected):
    assert normalize_control_id(raw) == expected


@pytest.mark.parametrize("bad", ["", "AC", "2-AC", "access control", "AC-x", "ACC-2"])
def test_normalize_rejects_garbage(bad):
    with pytest.raises(ValueError):
        normalize_control_id(bad)


def test_label_and_family():
    assert label_from_id("ac-2") == "AC-2"
    assert label_from_id("ac-2.1") == "AC-2(1)"
    assert family_of("IA-5(1)") == "ia"

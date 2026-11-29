"""Control-ID helpers.

OSCAL ids look like ``ac-2`` and ``ac-2.1``; humans (and SSPs) write ``AC-2``
and ``AC-2(1)``. Everything in this project keys on the OSCAL form, so SSP
parsing and the catalog agree on what "the same control" means.
"""

from __future__ import annotations

import re

_ID_RE = re.compile(r"^([a-z]{2})-0*(\d+)(?:[.(]0*(\d+)\)?)?$")


def normalize_control_id(raw: str) -> str:
    """Return the OSCAL-style id for any common spelling.

    >>> normalize_control_id("AC-2(1)")
    'ac-2.1'
    >>> normalize_control_id(" ac-02 ")
    'ac-2'
    """
    text = re.sub(r"\s+", "", str(raw)).lower()
    match = _ID_RE.match(text)
    if not match:
        raise ValueError(f"Not a valid NIST 800-53 control id: {raw!r}")
    family, number, enhancement = match.groups()
    base = f"{family}-{int(number)}"
    return f"{base}.{int(enhancement)}" if enhancement else base


def label_from_id(control_id: str) -> str:
    """Human label for an OSCAL id: ``ac-2.1`` -> ``AC-2(1)``."""
    norm = normalize_control_id(control_id)
    if "." in norm:
        base, enh = norm.split(".", 1)
        return f"{base.upper()}({enh})"
    return norm.upper()


def family_of(control_id: str) -> str:
    """Family id for a control id: ``ac-2.1`` -> ``ac``."""
    return normalize_control_id(control_id).split("-", 1)[0]

"""Parser for a Markdown System Security Plan (SSP).

Expected shape (see ``examples/sample_ssp.md``)::

    # System Security Plan: My Fictional System
    - System name: My Fictional System
    - Impact level: Moderate

    ## AC-2 Account Management
    - Status: implemented
    - Responsible role: IAM Team Lead
    - Evidence: EV-002 (Account review export); EV-003
    - Evidence date: 2026-03-01

    Free-text implementation statement, one or more paragraphs.

Each ``## <control id>`` heading starts a control section. Lines of the form
``- Field: value`` set fields; every other non-empty line is the statement.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .ids import label_from_id, normalize_control_id

STATUS_ALIASES = {
    "implemented": "implemented",
    "partially implemented": "partial",
    "partial": "partial",
    "planned": "planned",
    "not applicable": "not-applicable",
    "n/a": "not-applicable",
    "na": "not-applicable",
}
VALID_STATUSES = ("implemented", "partial", "planned", "not-applicable")

_HEADING_RE = re.compile(r"^##\s+([A-Za-z]{2}-\d+(?:\s*\(\d+\)|\.\d+)?)\s*[:\-\u2013\u2014]?\s*(.*)$")
_OTHER_H2_RE = re.compile(r"^##\s+")
_TITLE_RE = re.compile(r"^#\s+(?:System Security Plan\s*[:\-\u2013\u2014]\s*)?(.+)$", re.I)
_FIELD_RE = re.compile(
    r"^[-*]\s*(system name|impact level|last reviewed|status|responsible role|evidence date|evidence)\s*:\s*(.*)$",
    re.I,
)


def normalize_status(raw: str | None) -> str | None:
    """Canonical status for common spellings, or None if unrecognized."""
    if raw is None:
        return None
    return STATUS_ALIASES.get(re.sub(r"\s+", " ", raw.strip().lower()))


def _parse_date(raw: str) -> date | None:
    match = re.search(r"\d{4}-\d{2}-\d{2}", raw or "")
    if not match:
        return None
    try:
        return date.fromisoformat(match.group(0))
    except ValueError:
        return None


@dataclass
class SSPControl:
    control_id: str                      # normalized OSCAL id
    label: str
    heading_title: str = ""
    status_raw: str | None = None
    responsible_role: str = ""
    evidence: list[str] = field(default_factory=list)
    evidence_date_raw: str = ""
    statement: str = ""
    line: int = 0

    @property
    def status(self) -> str | None:
        return normalize_status(self.status_raw)

    @property
    def evidence_date(self) -> date | None:
        return _parse_date(self.evidence_date_raw)

    @property
    def word_count(self) -> int:
        return len(self.statement.split())


@dataclass
class SSP:
    system_name: str = "Unnamed system"
    impact_level: str = ""
    last_reviewed: date | None = None
    controls: dict[str, SSPControl] = field(default_factory=dict)
    duplicates: list[str] = field(default_factory=list)
    source: str = ""

    def get(self, control_id: str) -> SSPControl | None:
        try:
            return self.controls.get(normalize_control_id(control_id))
        except ValueError:
            return None


def parse_ssp(text: str, source: str = "") -> SSP:
    ssp = SSP(source=source)
    current: SSPControl | None = None
    statement_lines: list[str] = []
    title_seen = False

    def finish() -> None:
        nonlocal current, statement_lines
        if current is not None:
            current.statement = "\n".join(statement_lines).strip()
            if current.control_id in ssp.controls:
                ssp.duplicates.append(current.control_id)  # keep the first section
            else:
                ssp.controls[current.control_id] = current
        current, statement_lines = None, []

    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()

        heading = _HEADING_RE.match(line)
        if heading:
            finish()
            cid = normalize_control_id(heading.group(1))
            current = SSPControl(control_id=cid, label=label_from_id(cid),
                                 heading_title=heading.group(2).strip(), line=number)
            continue
        if _OTHER_H2_RE.match(line):
            finish()          # some other section ("## Notes"): not part of a control
            continue

        if not title_seen and current is None:
            title = _TITLE_RE.match(line)
            if title and not line.startswith("##"):
                ssp.system_name = title.group(1).strip()
                title_seen = True
                continue

        field_match = _FIELD_RE.match(line)
        if field_match:
            key, value = field_match.group(1).lower(), field_match.group(2).strip()
            if current is None:
                if key == "system name" and value:
                    ssp.system_name = value
                elif key == "impact level":
                    ssp.impact_level = value
                elif key == "last reviewed":
                    ssp.last_reviewed = _parse_date(value)
                continue
            if key == "status":
                current.status_raw = value or None
            elif key == "responsible role":
                current.responsible_role = value
            elif key == "evidence":
                current.evidence.extend(p.strip() for p in value.split(";") if p.strip())
            elif key == "evidence date":
                current.evidence_date_raw = value
            continue

        if current is not None and line and not line.startswith("<!--"):
            statement_lines.append(line)

    finish()
    return ssp


def load_ssp(path: str | Path) -> SSP:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"SSP file not found: {path}")
    return parse_ssp(path.read_text(encoding="utf-8"), source=str(path))

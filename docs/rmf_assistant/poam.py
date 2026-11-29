"""Plan of Action & Milestones (POA&M) generation."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .ids import label_from_id
from .models import Catalog
from .rules import SEVERITY_RANK, Finding
from .analysis import Verdict
from .ssp import SSP

DUE_DAYS = {"high": 30, "medium": 90, "low": 180}

POAM_COLUMNS = ["POAM ID", "Control", "Control Title", "Weakness", "Severity", "Point of Contact",
                "Planned Remediation", "Scheduled Completion", "Status", "Detected By"]


@dataclass
class PoamItem:
    poam_id: str
    control_id: str
    control_label: str
    control_title: str
    weakness: str
    severity: str
    point_of_contact: str
    remediation: str
    scheduled_completion: date
    status: str
    detected_by: str


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    return [i for i in items if i and not (i in seen or seen.add(i))]


def build_poam(findings: list[Finding], verdicts: dict[str, Verdict], ssp: SSP,
               catalog: Catalog, control_ids: list[str], as_of: date) -> list[PoamItem]:
    """One POA&M row per control that has findings or a weak/missing verdict."""
    by_control: dict[str, list[Finding]] = {}
    for f in findings:
        by_control.setdefault(f.control_id, []).append(f)

    rows: list[tuple[int, int, PoamItem]] = []
    order = {cid: i for i, cid in enumerate(control_ids)}
    candidates = _unique(list(by_control) + [c for c, v in verdicts.items() if v.verdict in ("weak", "missing")])

    for cid in candidates:
        fs = by_control.get(cid, [])
        verdict = verdicts.get(cid)
        weak = verdict is not None and verdict.verdict in ("weak", "missing")

        severities = [f.severity for f in fs] or (["medium"] if weak else ["low"])
        severity = max(severities, key=SEVERITY_RANK.__getitem__)

        weakness = _unique([f.message for f in fs])
        remediation = _unique([f.remediation for f in fs])
        sources = _unique([f.rule_id for f in fs])
        if weak and verdict is not None:
            if verdict.verdict == "weak":
                weakness.append(f"Assessment: {verdict.reason}")
            if verdict.suggested_rewrite:
                remediation.append(f"Suggested wording: {verdict.suggested_rewrite}")
            sources.append(f"analysis:{verdict.source}")

        entry = ssp.controls.get(cid)
        control = catalog.controls.get(cid)
        rows.append((-SEVERITY_RANK[severity], order.get(cid, 10**6), PoamItem(
            poam_id="",
            control_id=cid,
            control_label=label_from_id(cid),
            control_title=control.title if control else "",
            weakness=" ".join(weakness),
            severity=severity,
            point_of_contact=(entry.responsible_role if entry and entry.responsible_role else "Unassigned"),
            remediation=" ".join(remediation),
            scheduled_completion=as_of + timedelta(days=DUE_DAYS[severity]),
            status="Open",
            detected_by=", ".join(sources),
        )))

    rows.sort(key=lambda r: (r[0], r[1]))
    items = [r[2] for r in rows]
    for n, item in enumerate(items, start=1):
        item.poam_id = f"POAM-{n:03d}"
    return items


def write_poam_csv(items: list[PoamItem], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:   # utf-8-sig: opens cleanly in Excel
        writer = csv.writer(fh)
        writer.writerow(POAM_COLUMNS)
        for i in items:
            writer.writerow([i.poam_id, i.control_label, i.control_title, i.weakness, i.severity.capitalize(),
                             i.point_of_contact, i.remediation, i.scheduled_completion.isoformat(),
                             i.status, i.detected_by])
    return path


def write_findings_csv(findings: list[Finding], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Control", "Rule", "Severity", "Finding", "Remediation"])
        for f in findings:
            writer.writerow([label_from_id(f.control_id), f.rule_id, f.severity.capitalize(), f.message, f.remediation])
    return path

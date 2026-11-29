"""The assessment pipeline: SSP + baseline + catalog -> findings, verdicts, POA&M, stats."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .analysis import Analyzer, Verdict, analyze_all
from .ids import family_of, normalize_control_id
from .models import Catalog
from .poam import PoamItem, build_poam
from .rules import Finding, RuleContext, run_rules
from .ssp import SSP


@dataclass
class FamilyStats:
    family_id: str
    title: str
    total: int = 0
    implemented: int = 0
    partial: int = 0
    planned: int = 0
    not_applicable: int = 0
    missing: int = 0          # no section in the SSP
    invalid: int = 0          # section exists but status missing/unrecognized
    findings: int = 0

    @property
    def percent_implemented(self) -> float:
        return round(100 * self.implemented / self.total, 1) if self.total else 0.0


@dataclass
class AssessmentResult:
    system_name: str
    impact_level: str
    as_of: date
    analyzer_name: str
    stale_days: int
    control_ids: list[str]
    findings: list[Finding]
    verdicts: dict[str, Verdict]
    poam: list[PoamItem]
    family_stats: list[FamilyStats]
    not_in_catalog: list[str] = field(default_factory=list)

    @property
    def severity_counts(self) -> dict[str, int]:
        counts = {"high": 0, "medium": 0, "low": 0}
        for f in self.findings:
            counts[f.severity] += 1
        return counts

    @property
    def total_controls(self) -> int:
        return len(self.control_ids)

    @property
    def percent_implemented(self) -> float:
        implemented = sum(s.implemented for s in self.family_stats)
        return round(100 * implemented / self.total_controls, 1) if self.total_controls else 0.0

    @property
    def stale_evidence(self) -> list[Finding]:
        return [f for f in self.findings if f.rule_id == "R006"]


def assess(catalog: Catalog, ssp: SSP, control_ids: list[str], analyzer: Analyzer,
           as_of: date, stale_days: int = 365) -> AssessmentResult:
    scope: list[str] = []
    for raw in control_ids:
        cid = normalize_control_id(raw)
        if cid not in scope:
            scope.append(cid)

    ctx = RuleContext(catalog=catalog, ssp=ssp, control_ids=scope, as_of=as_of, stale_days=stale_days)
    findings = run_rules(ctx)
    verdicts = analyze_all(analyzer, catalog, ssp, scope)
    poam = build_poam(findings, verdicts, ssp, catalog, scope, as_of)

    titles = {f.id: f.title for f in catalog.families}
    stats: dict[str, FamilyStats] = {}
    for cid in scope:
        fam = family_of(cid)
        row = stats.setdefault(fam, FamilyStats(fam, titles.get(fam, fam.upper())))
        row.total += 1
        entry = ssp.controls.get(cid)
        if entry is None:
            row.missing += 1
        elif entry.status == "implemented":
            row.implemented += 1
        elif entry.status == "partial":
            row.partial += 1
        elif entry.status == "planned":
            row.planned += 1
        elif entry.status == "not-applicable":
            row.not_applicable += 1
        else:
            row.invalid += 1
    for f in findings:
        fam = family_of(f.control_id)
        if fam in stats:
            stats[fam].findings += 1

    return AssessmentResult(
        system_name=ssp.system_name, impact_level=ssp.impact_level, as_of=as_of,
        analyzer_name=analyzer.name, stale_days=stale_days, control_ids=scope,
        findings=findings, verdicts=verdicts, poam=poam,
        family_stats=sorted(stats.values(), key=lambda s: s.family_id),
        not_in_catalog=[c for c in scope if c not in catalog],
    )

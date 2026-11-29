"""Rule-based SSP checks (the deterministic half of the assessment).

Same idea as a data-quality rule engine: each rule inspects the plan against
the baseline and yields findings. Rules never call an LLM and never guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Callable, Iterable

from .ids import label_from_id
from .models import Catalog
from .ssp import SSP, VALID_STATUSES

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}
_PLACEHOLDER_RE = re.compile(r"\[(?:Assignment|Selection)\b[^\]]*\]|\bTBD\b|\bTODO\b|\bXXX\b", re.I)


@dataclass(frozen=True)
class Finding:
    control_id: str
    rule_id: str
    severity: str          # high | medium | low
    message: str
    remediation: str


@dataclass
class RuleContext:
    catalog: Catalog
    ssp: SSP
    control_ids: list[str]          # baseline scope, normalized, in order
    as_of: date
    stale_days: int = 365
    min_statement_words: int = 15
    min_na_words: int = 8


RuleFunc = Callable[[RuleContext], Iterable[Finding]]
RULES: list[RuleFunc] = []


def rule(rule_id: str, name: str) -> Callable[[RuleFunc], RuleFunc]:
    def register(func: RuleFunc) -> RuleFunc:
        func.rule_id = rule_id  # type: ignore[attr-defined]
        func.rule_name = name   # type: ignore[attr-defined]
        RULES.append(func)
        return func
    return register


def _entries(ctx: RuleContext):
    """(control_id, label, SSPControl) for baseline controls that have a section."""
    for cid in ctx.control_ids:
        entry = ctx.ssp.controls.get(cid)
        if entry is not None:
            yield cid, label_from_id(cid), entry


@rule("R001", "missing-control")
def missing_control(ctx: RuleContext) -> Iterable[Finding]:
    for cid in ctx.control_ids:
        if cid not in ctx.ssp.controls:
            label = label_from_id(cid)
            yield Finding(cid, "R001", "high",
                          f"{label} is in the baseline but has no section in the SSP.",
                          f"Add a section for {label} with status, responsible role, evidence, and an implementation statement.")


@rule("R002", "empty-statement")
def empty_statement(ctx: RuleContext) -> Iterable[Finding]:
    for cid, label, entry in _entries(ctx):
        if not entry.statement.strip():
            yield Finding(cid, "R002", "high", f"{label} has no implementation statement.",
                          f"Describe how {label} is met (or, if not applicable, why).")


@rule("R003", "invalid-status")
def invalid_status(ctx: RuleContext) -> Iterable[Finding]:
    allowed = "implemented, partially implemented, planned, not applicable"
    for cid, label, entry in _entries(ctx):
        if entry.status_raw is None:
            yield Finding(cid, "R003", "medium", f"{label} has no status.",
                          f"Set the status to one of: {allowed}.")
        elif entry.status is None:
            yield Finding(cid, "R003", "medium",
                          f"{label} status '{entry.status_raw}' is not a recognized value.",
                          f"Use one of: {allowed}.")


@rule("R004", "missing-role")
def missing_role(ctx: RuleContext) -> Iterable[Finding]:
    for cid, label, entry in _entries(ctx):
        if entry.status != "not-applicable" and not entry.responsible_role.strip():
            yield Finding(cid, "R004", "medium", f"{label} has no responsible role.",
                          f"Name the role accountable for {label}.")


@rule("R005", "missing-evidence")
def missing_evidence(ctx: RuleContext) -> Iterable[Finding]:
    for cid, label, entry in _entries(ctx):
        if entry.status in ("implemented", "partial") and not entry.evidence:
            severity = "high" if entry.status == "implemented" else "medium"
            yield Finding(cid, "R005", severity,
                          f"{label} is marked {entry.status} but cites no evidence.",
                          f"Reference at least one evidence artifact (ID and description) for {label}.")


@rule("R006", "stale-evidence")
def stale_evidence(ctx: RuleContext) -> Iterable[Finding]:
    for cid, label, entry in _entries(ctx):
        if not entry.evidence:
            continue
        when = entry.evidence_date
        if when is None:
            yield Finding(cid, "R006", "low", f"{label} evidence has no valid date (use YYYY-MM-DD).",
                          f"Add an 'Evidence date' for {label}.")
            continue
        age = (ctx.as_of - when).days
        if age > ctx.stale_days:
            yield Finding(cid, "R006", "medium",
                          f"{label} evidence is {age} days old (limit {ctx.stale_days}).",
                          f"Collect fresh evidence for {label} and update the evidence date.")


@rule("R007", "unfilled-placeholder")
def unfilled_placeholder(ctx: RuleContext) -> Iterable[Finding]:
    for cid, label, entry in _entries(ctx):
        match = _PLACEHOLDER_RE.search(entry.statement)
        if match:
            yield Finding(cid, "R007", "medium",
                          f"{label} statement still contains a placeholder: {match.group(0)}",
                          "Replace the placeholder with the organization-defined value.")


@rule("R008", "thin-statement")
def thin_statement(ctx: RuleContext) -> Iterable[Finding]:
    for cid, label, entry in _entries(ctx):
        words = entry.word_count
        if entry.status != "not-applicable" and 0 < words < ctx.min_statement_words:
            yield Finding(cid, "R008", "low",
                          f"{label} statement is only {words} words (minimum {ctx.min_statement_words}).",
                          f"Expand {label}: who does what, with which mechanism, how often.")


@rule("R009", "unknown-control")
def unknown_control(ctx: RuleContext) -> Iterable[Finding]:
    for cid, entry in ctx.ssp.controls.items():
        label = entry.label
        if cid not in ctx.catalog:
            yield Finding(cid, "R009", "low", f"{label} is in the SSP but not in the catalog.",
                          "Check the control id for typos or remove the section.")
        elif ctx.catalog.get(cid).withdrawn:
            yield Finding(cid, "R009", "medium", f"{label} is a withdrawn control.",
                          "Remove it and address the control it was incorporated into.")


@rule("R010", "na-justification")
def na_justification(ctx: RuleContext) -> Iterable[Finding]:
    for cid, label, entry in _entries(ctx):
        if entry.status == "not-applicable" and entry.word_count < ctx.min_na_words:
            yield Finding(cid, "R010", "medium",
                          f"{label} is marked not applicable without a real justification.",
                          f"Explain why {label} does not apply to this system.")


@rule("R011", "duplicate-section")
def duplicate_section(ctx: RuleContext) -> Iterable[Finding]:
    for cid in ctx.ssp.duplicates:
        yield Finding(cid, "R011", "low", f"{label_from_id(cid)} appears more than once; only the first section was used.",
                      "Merge or delete the duplicate section.")


def run_rules(ctx: RuleContext, rules: Iterable[RuleFunc] | None = None) -> list[Finding]:
    """Run rules and return findings ordered by severity, then baseline order."""
    findings: list[Finding] = []
    for func in (rules if rules is not None else RULES):
        findings.extend(func(ctx))
    order = {cid: i for i, cid in enumerate(ctx.control_ids)}
    findings.sort(key=lambda f: (-SEVERITY_RANK[f.severity], order.get(f.control_id, 10**6), f.rule_id))
    return findings

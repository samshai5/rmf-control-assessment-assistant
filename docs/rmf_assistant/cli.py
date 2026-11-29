"""Command-line interface: ``rmf summary|show|export``."""

from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import date
from pathlib import Path

from .analysis import AnalysisError, AnthropicAnalyzer, MockAnalyzer
from .assess import assess
from .ids import label_from_id
from .models import Catalog
from .oscal import OSCALError, load_baseline, load_catalog
from .poam import write_findings_csv, write_poam_csv
from .report import write_report
from .ssp import load_ssp

DEFAULT_CATALOG = os.environ.get("RMF_CATALOG", "data/NIST_SP-800-53_rev5_catalog.json")


def _load(args: argparse.Namespace) -> tuple[Catalog, list[str] | None]:
    catalog = load_catalog(args.catalog)
    ids = None
    if getattr(args, "baseline", None):
        baseline = load_baseline(args.baseline)
        ids = baseline.control_ids
    return catalog, ids


def cmd_summary(args: argparse.Namespace) -> int:
    catalog, ids = _load(args)
    print(f"{catalog.title}\nversion {catalog.version or '?'}  (OSCAL {catalog.oscal_version or '?'})")
    print(f"{len(catalog)} controls/enhancements, {len(catalog.active())} not withdrawn\n")
    selected = None
    if ids is not None:
        found, missing = catalog.select(ids)
        selected = {c.id for c in found}
        print(f"Baseline selects {len(ids)} ids: {len(found)} found in catalog, {len(missing)} missing")
        if missing:
            print("  missing:", ", ".join(missing))
        print()
    print(f"{'Family':<6} {'Title':<42} {'Controls':>8}" + ("  In baseline" if selected is not None else ""))
    for fam in catalog.families:
        members = catalog.in_family(fam.id)
        row = f"{fam.id.upper():<6} {fam.title:<42} {len(members):>8}"
        if selected is not None:
            row += f"  {sum(1 for c in members if c.id in selected):>11}"
        print(row)
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.catalog)
    control = catalog.get(args.control_id)
    print(f"{control.label}  {control.title}")
    print(f"Family: {control.family_title}" + ("   [WITHDRAWN]" if control.withdrawn else ""))
    if control.statement:
        print("\nStatement:\n" + control.statement)
    if args.guidance and control.guidance:
        print("\nGuidance:\n" + control.guidance)
    if control.enhancements:
        print("\nEnhancements:", ", ".join(catalog.get(e).label for e in control.enhancements))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    catalog, ids = _load(args)
    controls = catalog.select(ids)[0] if ids is not None else catalog.active()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "label", "title", "family", "is_enhancement", "withdrawn", "statement", "guidance"])
        for c in controls:
            writer.writerow([c.id, c.label, c.title, c.family_title, c.is_enhancement,
                             c.withdrawn, c.statement, c.guidance])
    print(f"Wrote {len(controls)} controls to {out}")
    return 0


def cmd_assess(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.catalog)
    baseline = load_baseline(args.baseline)
    ssp = load_ssp(args.ssp)
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    analyzer = MockAnalyzer() if args.analyzer == "mock" else AnthropicAnalyzer()

    result = assess(catalog, ssp, baseline.control_ids, analyzer, as_of, stale_days=args.stale_days)

    out = Path(args.out_dir)
    poam_path = write_poam_csv(result.poam, out / "poam.csv")
    findings_path = write_findings_csv(result.findings, out / "findings.csv")
    report_path = write_report(result, out / "report.html")

    sev = result.severity_counts
    print(f"{result.system_name}  (as of {as_of}, analyzer: {result.analyzer_name})")
    print(f"{result.total_controls} controls in scope, {result.percent_implemented}% marked implemented")
    print(f"Findings: {sev['high']} high, {sev['medium']} medium, {sev['low']} low "
          f"-> {len(result.poam)} POA&M items\n")
    for f in result.findings[:10]:
        print(f"  [{f.severity.upper():<6}] {label_from_id(f.control_id):<8} {f.message}")
    if len(result.findings) > 10:
        print(f"  ... and {len(result.findings) - 10} more (see findings.csv)")
    if result.not_in_catalog:
        print(f"\nNote: {len(result.not_in_catalog)} baseline control(s) not found in the catalog.")
    print(f"\nWrote {poam_path}, {findings_path}, {report_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rmf", description="RMF Control Assessment Assistant")
    parser.add_argument("--catalog", default=DEFAULT_CATALOG,
                        help="OSCAL catalog JSON (default: $RMF_CATALOG or %(default)s)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("summary", help="Counts per control family")
    p.add_argument("--baseline", help="OSCAL baseline profile JSON to compare against")
    p.set_defaults(func=cmd_summary)

    p = sub.add_parser("show", help="Print one control")
    p.add_argument("control_id", help="e.g. AC-2, ac-2.1, 'AC-2(1)'")
    p.add_argument("--guidance", action="store_true", help="Include supplemental guidance")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("export", help="Export controls to CSV")
    p.add_argument("--baseline", help="Limit to controls in this baseline profile")
    p.add_argument("--out", default="output/controls.csv")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("assess", help="Check an SSP against a baseline; write POA&M, findings, and report")
    p.add_argument("ssp", help="SSP in Markdown (see examples/sample_ssp.md)")
    p.add_argument("--baseline", required=True, help="OSCAL baseline profile JSON")
    p.add_argument("--analyzer", choices=["mock", "anthropic"], default="mock",
                   help="mock = offline heuristics (default); anthropic = LLM via ANTHROPIC_API_KEY")
    p.add_argument("--out-dir", default="output")
    p.add_argument("--as-of", help="Assessment date, YYYY-MM-DD (default: today)")
    p.add_argument("--stale-days", type=int, default=365, help="Evidence older than this is stale")
    p.set_defaults(func=cmd_assess)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (OSCALError, AnalysisError, FileNotFoundError, KeyError, ValueError) as exc:
        print(f"error: {exc.args[0] if isinstance(exc, KeyError) else exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

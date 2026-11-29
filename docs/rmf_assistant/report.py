"""Self-contained HTML status report (no JavaScript, no external requests)."""

from __future__ import annotations

from html import escape
from pathlib import Path

from .assess import AssessmentResult
from .ids import label_from_id

_CSS = """
:root{--bg:#f6f7f9;--card:#fff;--text:#1d2530;--muted:#5b6675;--line:#dde2e8;--accent:#2457c5;
--high:#c62828;--medium:#c77700;--low:#2e7d32;--bar:#dbe6fb}
@media (prefers-color-scheme:dark){:root{--bg:#12161c;--card:#1b212a;--text:#e6e9ee;--muted:#9aa5b4;
--line:#2c3540;--accent:#7aa2f7;--high:#ef6b6b;--medium:#e0a040;--low:#6fbf73;--bar:#26354f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1100px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:1.6rem;margin:0 0 4px}h2{font-size:1.1rem;margin:32px 0 10px}
.sub{color:var(--muted);margin:0 0 20px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.card b{display:block;font-size:1.7rem}.card span{color:var(--muted);font-size:.85rem}
.table-wrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px}
table{border-collapse:collapse;width:100%}th,td{padding:9px 12px;text-align:left;vertical-align:top;
border-bottom:1px solid var(--line)}th{font-size:.78rem;text-transform:uppercase;color:var(--muted)}
tr:last-child td{border-bottom:0}.num{text-align:right;white-space:nowrap}
.bar{background:var(--bar);border-radius:6px;height:10px;min-width:120px}
.bar i{display:block;height:100%;background:var(--accent);border-radius:6px}
.sev{font-weight:600;text-transform:capitalize}.sev.high{color:var(--high)}
.sev.medium{color:var(--medium)}.sev.low{color:var(--low)}
.note{color:var(--muted);font-size:.85rem;margin-top:32px}
"""


def _e(value: object) -> str:
    return escape(str(value))


def render_report(result: AssessmentResult) -> str:
    sev = result.severity_counts
    cards = [
        (result.total_controls, "controls in scope"),
        (f"{result.percent_implemented}%", "marked implemented"),
        (sev["high"], "high findings"),
        (sev["medium"], "medium findings"),
        (sev["low"], "low findings"),
        (len(result.stale_evidence), "stale / undated evidence"),
    ]
    card_html = "".join(f'<div class="card"><b>{_e(v)}</b><span>{_e(label)}</span></div>' for v, label in cards)

    family_rows = "".join(
        f"<tr><td><b>{_e(s.family_id.upper())}</b> {_e(s.title)}</td>"
        f'<td><div class="bar"><i style="width:{s.percent_implemented}%"></i></div></td>'
        f'<td class="num">{s.percent_implemented}%</td>'
        f'<td class="num">{s.implemented}/{s.total}</td><td class="num">{s.partial}</td>'
        f'<td class="num">{s.planned}</td><td class="num">{s.not_applicable}</td>'
        f'<td class="num">{s.missing}</td><td class="num">{s.invalid}</td><td class="num">{s.findings}</td></tr>'
        for s in result.family_stats
    )

    finding_rows = "".join(
        f'<tr><td>{_e(label_from_id(f.control_id))}</td><td class="sev {_e(f.severity)}">{_e(f.severity)}</td>'
        f"<td>{_e(f.rule_id)}</td><td>{_e(f.message)}</td></tr>"
        for f in result.findings
    ) or '<tr><td colspan="4">No findings.</td></tr>'

    poam_rows = "".join(
        f"<tr><td>{_e(i.poam_id)}</td><td>{_e(i.control_label)}</td>"
        f'<td class="sev {_e(i.severity)}">{_e(i.severity)}</td><td>{_e(i.point_of_contact)}</td>'
        f'<td class="num">{_e(i.scheduled_completion.isoformat())}</td></tr>'
        for i in result.poam
    ) or '<tr><td colspan="5">No open items.</td></tr>'

    stale_rows = "".join(
        f"<tr><td>{_e(label_from_id(f.control_id))}</td><td>{_e(f.message)}</td></tr>"
        for f in result.stale_evidence
    ) or '<tr><td colspan="2">No stale evidence.</td></tr>'

    caveat = ""
    if result.not_in_catalog:
        caveat = (f'<p class="note">{len(result.not_in_catalog)} baseline control(s) were not found in the '
                  f"catalog: {_e(', '.join(label_from_id(c) for c in result.not_in_catalog))}.</p>")

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SSP assessment: {_e(result.system_name)}</title><style>{_CSS}</style></head>
<body><main>
<h1>{_e(result.system_name)}</h1>
<p class="sub">Impact level: {_e(result.impact_level or "not stated")} &middot; as of {_e(result.as_of.isoformat())}
&middot; analyzer: {_e(result.analyzer_name)} &middot; evidence older than {result.stale_days} days is stale</p>
<div class="cards">{card_html}</div>

<h2>Status by control family</h2>
<div class="table-wrap"><table><thead><tr><th>Family</th><th>Implemented</th><th class="num">%</th>
<th class="num">Impl.</th><th class="num">Partial</th><th class="num">Planned</th><th class="num">N/A</th>
<th class="num">Missing</th><th class="num">Bad status</th><th class="num">Findings</th></tr></thead>
<tbody>{family_rows}</tbody></table></div>

<h2>POA&amp;M items</h2>
<div class="table-wrap"><table><thead><tr><th>ID</th><th>Control</th><th>Severity</th>
<th>Point of contact</th><th class="num">Due</th></tr></thead><tbody>{poam_rows}</tbody></table></div>

<h2>Findings</h2>
<div class="table-wrap"><table><thead><tr><th>Control</th><th>Severity</th><th>Rule</th><th>Finding</th></tr></thead>
<tbody>{finding_rows}</tbody></table></div>

<h2>Stale evidence</h2>
<div class="table-wrap"><table><thead><tr><th>Control</th><th>Detail</th></tr></thead>
<tbody>{stale_rows}</tbody></table></div>
{caveat}
<p class="note">Generated by RMF Control Assessment Assistant from a fictional SSP and public NIST data.
Findings are a first-pass aid, not an authorization decision; a human reviewer owns every conclusion.</p>
</main></body></html>
"""


def write_report(result: AssessmentResult, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report(result), encoding="utf-8")
    return path

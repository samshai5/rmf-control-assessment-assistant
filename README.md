# RMF Control Assessment Assistant

Automates the first pass of a NIST Risk Management Framework (RMF) SSP review.
It parses NIST SP 800-53 from OSCAL, checks a System Security Plan (SSP) against a
baseline with deterministic rules, asks an LLM (or an offline mock) whether each
implementation statement is actually adequate, and generates a POA&M plus an HTML
status report.

> Uses only public NIST data and a **fictional** system. Output is a review aid,
> not an authorization decision; a human owns every conclusion.

## Live demo

**[Run it in your browser](https://samshai5.github.io/rmf-control-assessment-assistant/)**: edit the fictional SSP and the real tool
re-runs the assessment client-side (Python via Pyodide/WebAssembly, mock analyzer, 12-control demo baseline).
Source is in `docs/`; regenerate it after code changes with `python scripts/build_demo.py`.

## Try it in 60 seconds (offline, no API key)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest

rmf --catalog examples/demo_catalog.json assess examples/sample_ssp.md \
    --baseline examples/demo_baseline.json --as-of 2026-11-25
```

Output (abridged):

```
Riverbend Benefits Portal (FICTIONAL)  (as of 2026-11-25, analyzer: mock)
12 controls in scope, 41.7% marked implemented
Findings: 4 high, 5 medium, 2 low -> 10 POA&M items

  [HIGH  ] AC-3     AC-3 is marked implemented but cites no evidence.
  [HIGH  ] AU-6     AU-6 is in the baseline but has no section in the SSP.
  [MEDIUM] AC-2     AC-2 evidence is 564 days old (limit 365).
  [MEDIUM] AC-17    AC-17 statement still contains a placeholder: [Assignment: frequency]
  [LOW   ] AC-6     AC-6 statement is only 6 words (minimum 15).
  ...
Wrote output/poam.csv, output/findings.csv, output/report.html
```

Open `output/report.html` for the status dashboard (percent implemented by control
family, POA&M table, findings, stale evidence). `output/poam.csv` opens in Excel.

On Windows you can run the whole thing with one PowerShell command:

```powershell
.\scripts\run_assessment.ps1 -Open
```

## Using real NIST data

```bash
python scripts/fetch_nist_data.py     # downloads the Rev 5 catalog + Low/Moderate/High baselines
rmf summary --baseline data/NIST_SP-800-53_rev5_MODERATE-baseline_profile.json
rmf show "AC-2(1)" --guidance
rmf assess my_ssp.md --baseline data/NIST_SP-800-53_rev5_MODERATE-baseline_profile.json
```

(`--catalog` defaults to `data/NIST_SP-800-53_rev5_catalog.json`; set `RMF_CATALOG` to change it.)

## How it works

```mermaid
flowchart LR
    A[NIST OSCAL catalog + baseline profile] --> P[OSCAL parser]
    S[SSP in Markdown] --> SP[SSP parser]
    P --> R[Rule engine R001-R011]
    SP --> R
    P --> L[Statement analyzer]
    SP --> L
    L -.-> M[Mock: offline heuristics]
    L -.-> C[Claude API: structured JSON]
    R --> O[POA&M builder]
    L --> O
    O --> X[poam.csv + findings.csv + report.html]
```

**1. Rules (deterministic).** Same idea as a data-quality rule engine: each rule inspects the plan and yields findings.

| Rule | Checks | Severity |
|---|---|---|
| R001 | Baseline control has no SSP section | high |
| R002 | Section has no implementation statement | high |
| R003 | Status missing or not one of implemented / partially implemented / planned / not applicable | medium |
| R004 | No responsible role | medium |
| R005 | Marked implemented/partial but no evidence cited | high / medium |
| R006 | Evidence older than `--stale-days` (default 365) or undated | medium / low |
| R007 | Unfilled placeholder (`[Assignment: ...]`, TBD, TODO) | medium |
| R008 | Statement under 15 words | low |
| R009 | SSP control not in the catalog, or withdrawn | low / medium |
| R010 | "Not applicable" without a real justification | medium |
| R011 | Duplicate control section | low |

**2. Statement analysis.** For each in-scope control an analyzer returns a structured
verdict (`adequate` / `weak` / `missing`), a reason, and a suggested rewrite.

- `--analyzer mock` (default): deterministic heuristics, no network. Rewrites are
  clearly labeled `[TEMPLATE]` placeholders, not generated text.
- `--analyzer anthropic`: sends the control requirement and SSP entry to the Anthropic
  Messages API (`ANTHROPIC_API_KEY`; model via `RMF_LLM_MODEL`). The SSP text is passed as
  untrusted data, the reply must be strict JSON, invalid replies are rejected, and a
  failure on one control is recorded as `unknown` instead of stopping the run.

**3. POA&M.** One row per control with findings or a weak verdict: weakness, severity,
point of contact (the SSP's responsible role), planned remediation, and a due date
(30 / 90 / 180 days from the assessment date for high / medium / low).

## SSP format

See `examples/sample_ssp.md`. Each control is a `## AC-2 Title` section with
`- Status:`, `- Responsible role:`, `- Evidence:` (separate items with `;`) and
`- Evidence date: YYYY-MM-DD` lines, followed by the implementation statement.

## Layout

```
src/rmf_assistant/
  ids.py       control-ID normalization (AC-2(1) <-> ac-2.1)
  models.py    Catalog, Control, Family
  oscal.py     OSCAL catalog / profile parser (stdlib only)
  ssp.py       Markdown SSP parser
  rules.py     rule engine and findings
  analysis.py  MockAnalyzer, AnthropicAnalyzer, Verdict
  poam.py      POA&M builder and CSV writers
  assess.py    pipeline and per-family statistics
  report.py    self-contained HTML report
  cli.py       rmf summary | show | export | assess
examples/      fictional SSP, demo catalog and baseline (offline demo)
tests/         pytest suite
scripts/       fetch_nist_data.py, run_assessment.ps1
```

## Limitations

- `examples/demo_catalog.json` is a small hand-written paraphrase so the demo runs
  offline; use the downloaded NIST catalog for real work.
- The Anthropic analyzer is unit-tested with a mocked HTTP transport; run it against
  the live API with your own key before relying on it.
- Mock heuristics catch vague wording, not wrong claims. Nothing here verifies that a
  control is actually implemented.
- Not built: SQLite evidence tracking, a REST API, XLSX export.

## License

MIT

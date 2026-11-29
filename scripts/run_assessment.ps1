<#
.SYNOPSIS
    Runs the RMF assessment pipeline end to end and (optionally) opens the HTML report.

.DESCRIPTION
    Wraps `python -m rmf_assistant assess`. Paths are relative to the repository root.
    With no arguments it runs the offline demo (sample SSP, demo catalog, mock analyzer).

.EXAMPLE
    .\scripts\run_assessment.ps1 -Open

.EXAMPLE
    # Real NIST data (run scripts/fetch_nist_data.py first) and a fixed date for repeatable output
    .\scripts\run_assessment.ps1 -Catalog data/NIST_SP-800-53_rev5_catalog.json `
        -Baseline data/NIST_SP-800-53_rev5_MODERATE-baseline_profile.json -AsOf 2026-11-25
#>
[CmdletBinding()]
param(
    [string]$Ssp      = "examples/sample_ssp.md",
    [string]$Baseline = "examples/demo_baseline.json",
    [string]$Catalog  = "examples/demo_catalog.json",
    [ValidateSet("mock", "anthropic")]
    [string]$Analyzer = "mock",
    [string]$OutDir   = "output",
    [string]$AsOf,
    [switch]$Open
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) { $python = Get-Command python3 -ErrorAction SilentlyContinue }
    if (-not $python) { throw "Python was not found on PATH. Install Python 3.10+ from python.org." }

    # Lets the script run straight from a clone, without `pip install -e .`
    $env:PYTHONPATH = Join-Path $repoRoot "src"

    $cliArgs = @("-m", "rmf_assistant", "--catalog", $Catalog,
                 "assess", $Ssp, "--baseline", $Baseline,
                 "--analyzer", $Analyzer, "--out-dir", $OutDir)
    if ($AsOf) { $cliArgs += @("--as-of", $AsOf) }

    & $python.Source @cliArgs
    if ($LASTEXITCODE -ne 0) { throw "Assessment failed (exit code $LASTEXITCODE)." }

    $report = Join-Path $OutDir "report.html"
    Write-Host "Report: $((Resolve-Path $report).Path)"
    if ($Open) { Invoke-Item $report }
}
finally {
    Pop-Location
}

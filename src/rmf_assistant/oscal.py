"""Parser for NIST SP 800-53 OSCAL JSON (catalogs and baseline profiles).

Standard library only. Handles the parts of OSCAL this project needs:

* catalog -> groups (families) -> controls -> nested controls (enhancements)
* statement / guidance / assessment-objective parts, flattened to readable text
* ``{{ insert: param, <id> }}`` tokens resolved to the parameter's value,
  or to an ``[Assignment: ...]`` / ``[Selection: ...]`` placeholder
* baseline profiles (``imports[].include-controls[].with-ids``)

Reference data (published by NIST in the usnistgov/oscal-content repository):
see ``data/README.md`` for download instructions.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ids import family_of, label_from_id, normalize_control_id
from .models import Catalog, Control, Family

_INSERT_RE = re.compile(r"\{\{\s*insert:\s*param\s*,\s*([\w.\-]+)\s*\}\}")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_MAX_PARAM_DEPTH = 5


class OSCALError(ValueError):
    """Raised when a file is not the OSCAL structure we expect."""


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #

def _prop(obj: dict[str, Any], name: str) -> str | None:
    """First property value with the given name (props with a class are skipped
    for 'label' so that alternate labels like 'zero-padded' don't win)."""
    for prop in obj.get("props", []):
        if prop.get("name") == name and not (name == "label" and prop.get("class")):
            return prop.get("value")
    return None


def _clean(text: str) -> str:
    """Collapse whitespace and turn markdown links into their link text."""
    text = _MD_LINK_RE.sub(r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _render_param(param: dict[str, Any], params: dict[str, dict[str, Any]], depth: int) -> str:
    """Human-readable text for one OSCAL parameter."""
    values = param.get("values")
    if values:
        return ", ".join(str(v) for v in values)

    select = param.get("select")
    if select:
        choices = [_resolve(str(c), params, depth + 1) for c in select.get("choice", [])]
        how_many = str(select.get("how-many", "one")).replace("-", " ")
        return f"[Selection ({how_many}): {'; '.join(choices)}]"

    label = param.get("label")
    if label:
        return f"[Assignment: {_resolve(str(label), params, depth + 1)}]"

    return f"[{param.get('id', 'parameter')}]"


def _resolve(text: str, params: dict[str, dict[str, Any]], depth: int = 0) -> str:
    """Replace ``{{ insert: param, X }}`` tokens. Unknown params are left readable."""
    if depth > _MAX_PARAM_DEPTH:
        return text

    def sub(match: re.Match[str]) -> str:
        pid = match.group(1)
        param = params.get(pid)
        if param is None:
            return f"[{pid}]"
        return _render_param(param, params, depth)

    return _INSERT_RE.sub(sub, text)


def _flatten_part(part: dict[str, Any], params: dict[str, dict[str, Any]], indent: int = 0) -> list[str]:
    """Flatten a part and its sub-parts to indented lines, keeping item labels."""
    lines: list[str] = []
    prose = part.get("prose")
    if prose:
        label = _prop(part, "label")
        text = _clean(_resolve(prose, params))
        lines.append(f"{'  ' * indent}{label + ' ' if label else ''}{text}")
        child_indent = indent + 1
    else:
        child_indent = indent
        # A part with a label but no prose (e.g. a lettered heading) keeps its label.
        label = _prop(part, "label")
        if label and part.get("parts"):
            lines.append(f"{'  ' * indent}{label}")
            child_indent = indent + 1
    for sub in part.get("parts", []):
        lines.extend(_flatten_part(sub, params, child_indent))
    return lines


def _parts_named(control: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return [p for p in control.get("parts", []) if p.get("name") == name]


# --------------------------------------------------------------------------- #
# Catalog parsing
# --------------------------------------------------------------------------- #

def _parse_control(
    raw: dict[str, Any],
    family: Family,
    parent: Control | None,
    out: dict[str, Control],
    inherited_params: dict[str, dict[str, Any]],
) -> None:
    if "id" not in raw:
        raise OSCALError("Found a control with no 'id'")

    try:
        cid = normalize_control_id(raw["id"])
    except ValueError:
        # Not a 800-53-style id; keep it but don't try to normalize.
        cid = str(raw["id"]).lower()

    params = {p["id"]: p for p in raw.get("params", []) if "id" in p}
    # Enhancements may reference their parent's params; inherit as a fallback.
    all_params = {**inherited_params, **params}

    statement_lines: list[str] = []
    for part in _parts_named(raw, "statement"):
        statement_lines.extend(_flatten_part(part, all_params))

    guidance_lines: list[str] = []
    for part in _parts_named(raw, "guidance"):
        guidance_lines.extend(_flatten_part(part, all_params))

    objective_lines: list[str] = []
    for part in _parts_named(raw, "assessment-objective"):
        objective_lines.extend(_flatten_part(part, all_params))

    try:
        label = label_from_id(cid)
    except ValueError:
        label = _prop(raw, "label") or cid.upper()

    control = Control(
        id=cid,
        label=_prop(raw, "label") or label,
        title=_clean(raw.get("title", "")),
        family_id=family.id,
        family_title=family.title,
        statement="\n".join(statement_lines),
        guidance="\n".join(guidance_lines),
        objectives=objective_lines,
        params={pid: _render_param(p, all_params, 0) for pid, p in params.items()},
        parent_id=parent.id if parent else None,
        withdrawn=(_prop(raw, "status") == "withdrawn"),
        sort_id=_prop(raw, "sort-id") or cid,
    )
    out[cid] = control
    if parent:
        parent.enhancements.append(cid)

    for child in raw.get("controls", []):
        _parse_control(child, family, control, out, all_params)


def parse_catalog(data: dict[str, Any]) -> Catalog:
    """Parse an already-loaded OSCAL catalog document."""
    root = data.get("catalog")
    if not isinstance(root, dict):
        raise OSCALError("Not an OSCAL catalog: top-level 'catalog' object is missing")

    meta = root.get("metadata", {})
    catalog = Catalog(
        title=meta.get("title", "Untitled catalog"),
        version=str(meta.get("version", "")),
        oscal_version=str(meta.get("oscal-version", "")),
    )

    controls: dict[str, Control] = {}
    for group in root.get("groups", []):
        family = Family(id=str(group.get("id", "")).lower(), title=_clean(group.get("title", "")))
        catalog.families.append(family)
        for raw in group.get("controls", []):
            _parse_control(raw, family, None, controls, {})

    if not controls:
        raise OSCALError("Catalog contains no controls")

    catalog.controls = controls
    return catalog


def load_catalog(path: str | Path) -> Catalog:
    """Load and parse an OSCAL catalog JSON file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Catalog not found at {path}. See data/README.md (or run "
            "scripts/fetch_nist_data.py) to download NIST's OSCAL catalog."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise OSCALError(f"{path} is not valid JSON: {exc}") from exc
    return parse_catalog(data)


# --------------------------------------------------------------------------- #
# Baseline profiles
# --------------------------------------------------------------------------- #

@dataclass
class Baseline:
    """A set of control ids (e.g. NIST's LOW / MODERATE / HIGH baselines)."""

    name: str
    control_ids: list[str] = field(default_factory=list)
    includes_all: bool = False  # profile said "include-all" (rare for baselines)

    def __len__(self) -> int:
        return len(self.control_ids)

    def __contains__(self, control_id: object) -> bool:
        try:
            return normalize_control_id(str(control_id)) in self.control_ids
        except ValueError:
            return False

    def families(self) -> list[str]:
        seen: list[str] = []
        for cid in self.control_ids:
            fam = family_of(cid)
            if fam not in seen:
                seen.append(fam)
        return seen


def parse_baseline(data: dict[str, Any]) -> Baseline:
    """Parse an already-loaded OSCAL profile document."""
    root = data.get("profile")
    if not isinstance(root, dict):
        raise OSCALError("Not an OSCAL profile: top-level 'profile' object is missing")

    name = root.get("metadata", {}).get("title", "Untitled profile")
    ids: list[str] = []
    includes_all = False

    for imp in root.get("imports", []):
        if "include-all" in imp:
            includes_all = True
        for block in imp.get("include-controls", []):
            for raw in block.get("with-ids", []):
                cid = normalize_control_id(raw)
                if cid not in ids:
                    ids.append(cid)
        excluded = {
            normalize_control_id(raw)
            for block in imp.get("exclude-controls", [])
            for raw in block.get("with-ids", [])
        }
        ids = [i for i in ids if i not in excluded]

    if not ids and not includes_all:
        raise OSCALError("Profile selects no controls")
    return Baseline(name=name, control_ids=ids, includes_all=includes_all)


def load_baseline(path: str | Path) -> Baseline:
    """Load a baseline profile JSON file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Baseline profile not found at {path}. See data/README.md.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise OSCALError(f"{path} is not valid JSON: {exc}") from exc
    return parse_baseline(data)

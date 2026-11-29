"""Data model for a parsed OSCAL catalog."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterable, Iterator

from .ids import normalize_control_id


@dataclass(frozen=True)
class Family:
    id: str
    title: str


@dataclass
class Control:
    id: str                       # OSCAL id, e.g. "ac-2" or "ac-2.1"
    label: str                    # Human label, e.g. "AC-2" or "AC-2(1)"
    title: str
    family_id: str
    family_title: str
    statement: str = ""           # Flattened requirement text, params resolved
    guidance: str = ""
    objectives: list[str] = field(default_factory=list)  # assessment objectives
    params: dict[str, str] = field(default_factory=dict)  # param id -> rendered text
    parent_id: str | None = None  # set for enhancements
    enhancements: list[str] = field(default_factory=list)  # child control ids
    withdrawn: bool = False
    sort_id: str = ""

    @property
    def is_enhancement(self) -> bool:
        return self.parent_id is not None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Catalog:
    title: str
    version: str
    oscal_version: str
    families: list[Family] = field(default_factory=list)
    controls: dict[str, Control] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.controls)

    def __iter__(self) -> Iterator[Control]:
        return iter(self.controls.values())

    def __contains__(self, control_id: object) -> bool:
        try:
            return normalize_control_id(str(control_id)) in self.controls
        except ValueError:
            return False

    def get(self, control_id: str) -> Control:
        """Look up a control by any common spelling (``AC-2(1)``, ``ac-2.1``)."""
        key = normalize_control_id(control_id)
        try:
            return self.controls[key]
        except KeyError:
            raise KeyError(f"Control {control_id!r} (as {key!r}) is not in this catalog") from None

    def active(self) -> list[Control]:
        """Controls that are not withdrawn."""
        return [c for c in self if not c.withdrawn]

    def in_family(self, family_id: str) -> list[Control]:
        fam = family_id.lower()
        return [c for c in self if c.family_id == fam]

    def select(self, control_ids: Iterable[str]) -> tuple[list[Control], list[str]]:
        """Resolve ids to controls. Returns ``(found, missing_ids)``, order preserved."""
        found: list[Control] = []
        missing: list[str] = []
        for raw in control_ids:
            try:
                found.append(self.get(raw))
            except (KeyError, ValueError):
                missing.append(str(raw))
        return found, missing

    def search(self, text: str) -> list[Control]:
        """Case-insensitive search over id, label, title, and statement."""
        needle = text.lower()
        return [
            c for c in self
            if needle in c.id or needle in c.title.lower()
            or needle in c.label.lower() or needle in c.statement.lower()
        ]

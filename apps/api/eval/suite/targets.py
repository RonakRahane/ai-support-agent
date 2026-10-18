from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

TARGETS_FILE = Path(__file__).resolve().parent / "targets.yaml"


@dataclass(frozen=True)
class Family:
    name: str
    target: float
    slices: tuple[str, ...]
    means: str


@dataclass(frozen=True)
class Metric:
    name: str
    target: float
    means: str


@dataclass(frozen=True)
class Targets:
    families: dict[str, Family]
    metrics: dict[str, Metric]
    global_never: tuple[str, ...]

    def family_of(self, slice_name: str) -> str | None:
        return next((f.name for f in self.families.values() if slice_name in f.slices), None)

    @property
    def slices(self) -> tuple[str, ...]:
        return tuple(name for family in self.families.values() for name in family.slices)


def load_targets(path: Path = TARGETS_FILE) -> Targets:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    families = {
        name: Family(name, float(spec["target"]), tuple(spec["slices"]), str(spec.get("means", "")))
        for name, spec in data["families"].items()
    }
    metrics = {
        name: Metric(name, float(spec["target"]), str(spec.get("means", "")))
        for name, spec in data["metrics"].items()
    }
    return Targets(families, metrics, tuple(str(item) for item in data.get("global_never") or ()))

"""Load and validate the governance policy file (classification, retention, access)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .findings import ConfigError, load_mapping


@dataclass(frozen=True)
class ClassificationTier:
    name: str
    rank: int
    description: str = ""


@dataclass(frozen=True)
class RetentionClass:
    name: str
    days: int
    legal_hold_eligible: bool


@dataclass(frozen=True)
class AccessTier:
    name: str
    rank: int
    max_classification: str


@dataclass(frozen=True)
class Policies:
    classification_tiers: dict[str, ClassificationTier]
    retention_classes: dict[str, RetentionClass]
    access_tiers: dict[str, AccessTier]

    def classification_rank(self, name: str) -> int | None:
        tier = self.classification_tiers.get(name)
        return tier.rank if tier else None

    def retention_days(self, name: str | None) -> int | None:
        cls = self.retention_classes.get(name or "")
        return cls.days if cls else None


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _items(data: dict[str, Any], key: str, errors: list[str]) -> list[dict[str, Any]]:
    raw = data.get(key)
    if not isinstance(raw, list) or not raw:
        errors.append(f"'{key}' must be a non-empty list")
        return []
    out = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"]:
            errors.append(f"{key}[{i}] must be a mapping with a non-empty 'name'")
        else:
            out.append(item)
    names = [i["name"] for i in out]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        errors.append(f"{key}: duplicate name '{dup}'")
    return out


def parse_policies(data: dict[str, Any]) -> Policies:
    errors: list[str] = []
    tiers: dict[str, ClassificationTier] = {}
    for t in _items(data, "classification_tiers", errors):
        if not _is_int(t.get("rank")):
            errors.append(f"classification tier '{t['name']}': 'rank' must be an integer")
            continue
        tiers[t["name"]] = ClassificationTier(t["name"], t["rank"], str(t.get("description", "")))
    ranks = [t.rank for t in tiers.values()]
    if len(set(ranks)) != len(ranks):
        errors.append("classification_tiers: ranks must be unique")

    retention: dict[str, RetentionClass] = {}
    for r in _items(data, "retention_schedule", errors):
        name = r["name"]
        if not _is_int(r.get("days")) or r["days"] <= 0:
            errors.append(f"retention class '{name}': 'days' must be a positive integer")
            continue
        if not isinstance(r.get("legal_hold_eligible"), bool):
            errors.append(f"retention class '{name}': 'legal_hold_eligible' must be true or false")
            continue
        retention[name] = RetentionClass(name, r["days"], r["legal_hold_eligible"])

    access: dict[str, AccessTier] = {}
    for a in _items(data, "access_tiers", errors):
        name = a["name"]
        if not _is_int(a.get("rank")):
            errors.append(f"access tier '{name}': 'rank' must be an integer")
            continue
        if a.get("max_classification") not in tiers:
            errors.append(
                f"access tier '{name}': unknown max_classification {a.get('max_classification')!r}"
            )
            continue
        access[name] = AccessTier(name, a["rank"], a["max_classification"])

    if errors:
        raise ConfigError("invalid policies:\n  - " + "\n  - ".join(errors))
    return Policies(tiers, retention, access)


def load_policies(path: str | Path) -> Policies:
    return parse_policies(load_mapping(path))

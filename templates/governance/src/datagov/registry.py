"""Domain and critical-data-element (CDE) registry."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .findings import ConfigError, Finding, load_mapping
from .policies import Policies


@dataclass(frozen=True)
class Domain:
    name: str
    owner: str | None
    description: str = ""


@dataclass(frozen=True)
class CDE:
    id: str
    name: str
    domain: str | None
    owner: str | None
    steward: str | None
    classification: str | None
    retention_class: str | None
    access_tier: str | None = None
    legal_hold: bool = False
    dataset: str | None = None


@dataclass(frozen=True)
class Registry:
    domains: dict[str, Domain]
    cdes: list[CDE]


def _s(v: Any) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def parse_registry(data: dict[str, Any]) -> Registry:
    raw_domains, raw_cdes = data.get("domains"), data.get("cdes")
    if not isinstance(raw_domains, list) or not isinstance(raw_cdes, list):
        raise ConfigError("registry: 'domains' and 'cdes' must both be lists")
    domains: dict[str, Domain] = {}
    for i, d in enumerate(raw_domains):
        if not isinstance(d, dict) or not _s(d.get("name")):
            raise ConfigError(f"registry: domains[{i}] needs a 'name'")
        domains[d["name"]] = Domain(d["name"], _s(d.get("owner")), str(d.get("description", "")))
    cdes: list[CDE] = []
    for i, c in enumerate(raw_cdes):
        if not isinstance(c, dict) or not _s(c.get("id")):
            raise ConfigError(f"registry: cdes[{i}] needs an 'id'")
        cdes.append(
            CDE(
                id=c["id"],
                name=str(c.get("name", c["id"])),
                domain=_s(c.get("domain")),
                owner=_s(c.get("owner")),
                steward=_s(c.get("steward")),
                classification=_s(c.get("classification")),
                retention_class=_s(c.get("retention_class")),
                access_tier=_s(c.get("access_tier")),
                legal_hold=bool(c.get("legal_hold", False)),
                dataset=_s(c.get("dataset")),
            )
        )
    return Registry(domains, cdes)


def load_registry(path: str | Path) -> Registry:
    return parse_registry(load_mapping(path))


def validate_registry(registry: Registry, policies: Policies) -> list[Finding]:
    """Every domain and CDE needs an owner; CDEs also need a steward and known policy refs."""
    out: list[Finding] = []
    for d in registry.domains.values():
        if not d.owner:
            out.append(Finding("REG-001", "domain has no owner", subject=f"domain:{d.name}"))
    seen: set[str] = set()
    for c in registry.cdes:
        s = f"cde:{c.id}"
        if c.id in seen:
            out.append(Finding("REG-002", "duplicate CDE id", subject=s))
        seen.add(c.id)
        if not c.owner:
            out.append(Finding("REG-001", "CDE has no owner", subject=s))
        if not c.steward:
            out.append(Finding("REG-003", "CDE has no steward", subject=s))
        if c.domain not in registry.domains:
            out.append(Finding("REG-004", f"unknown domain {c.domain!r}", subject=s))
        if c.classification not in policies.classification_tiers:
            out.append(Finding("REG-005", f"unknown classification {c.classification!r}", subject=s))
        if c.retention_class not in policies.retention_classes:
            out.append(Finding("REG-006", f"unknown retention class {c.retention_class!r}", subject=s))
        elif c.legal_hold and not policies.retention_classes[c.retention_class].legal_hold_eligible:
            out.append(
                Finding("REG-007", "legal hold set but retention class is not hold-eligible", subject=s)
            )
        if c.access_tier is not None and c.access_tier not in policies.access_tiers:
            out.append(Finding("REG-008", f"unknown access tier {c.access_tier!r}", subject=s))
        elif c.access_tier and c.classification in policies.classification_tiers:
            ceiling = policies.classification_rank(policies.access_tiers[c.access_tier].max_classification)
            if policies.classification_rank(c.classification) > ceiling:
                out.append(
                    Finding(
                        "REG-009",
                        f"access tier {c.access_tier!r} is not cleared for {c.classification!r} data",
                        subject=s,
                    )
                )
    return out

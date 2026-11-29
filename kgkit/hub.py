"""Hub: one site with one section per topic. Reads hub.yaml at the repository root.

Each section has its own settings file and records file; the engine code is shared. A section with
`enabled: false` is kept in the list but not built or run (for example a topic still being set up).

hub.yaml:
  title: <hub name>
  tagline: <one line>
  base_url: <site address, no trailing slash>
  legacy_root: <section id whose old single-site addresses redirect into its section>
  sections:
    - { id: <lower-case-id>, config: <settings file>, records: <records file>, enabled: true }
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from .common import KitError

ROOT = Path(__file__).resolve().parents[1]
HUB_FILE = ROOT / "hub.yaml"
DEFAULT = {"config": "kit.tinnitus.yaml", "records": "records/tinnitus.records.json"}


def load(path: str | Path | None = None) -> dict:
    p = Path(path) if path else HUB_FILE
    if not p.exists():
        raise KitError(f"Hub file not found: {p}")
    hub = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    base = p.resolve().parent
    seen = set()
    sections = []
    for i, s in enumerate(hub.get("sections") or [], 1):
        sid = str(s.get("id") or "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", sid):
            raise KitError(f"hub section {i}: id '{sid}' must be lower-case letters, digits and dashes")
        if sid in seen:
            raise KitError(f"hub section id '{sid}' appears twice")
        if sid in {"assets", "api", "hub", "context"}:
            raise KitError(f"hub section id '{sid}' is reserved")
        seen.add(sid)
        for key in ("config", "records"):
            if not s.get(key):
                raise KitError(f"hub section '{sid}': {key} is missing")
        sections.append({"id": sid, "config": base / s["config"], "records": base / s["records"],
                         "enabled": bool(s.get("enabled", True))})
    if not sections:
        raise KitError("hub file lists no sections")
    legacy = hub.get("legacy_root")
    if legacy and legacy not in seen:
        raise KitError(f"hub legacy_root '{legacy}' is not a section id")
    return {"title": hub.get("title") or "Atlas", "tagline": hub.get("tagline") or "",
            "base_url": (hub.get("base_url") or "").rstrip("/"), "legacy_root": legacy, "sections": sections, "path": p}


def enabled(hub: dict) -> list[dict]:
    return [s for s in hub["sections"] if s["enabled"]]


def default_paths(root: str | Path | None = None) -> tuple[str, str]:
    """Settings and records of the hub's main section (legacy_root, else the first enabled one), relative to
    the repository root. Falls back to the original single-topic paths when there is no hub file."""
    base = Path(root) if root else ROOT
    p = base / "hub.yaml"
    if not p.exists():
        return DEFAULT["config"], DEFAULT["records"]
    hub = load(p)
    pick = next((s for s in hub["sections"] if s["id"] == hub["legacy_root"]), None) or enabled(hub)[0]
    return (str(pick["config"].relative_to(base.resolve())), str(pick["records"].relative_to(base.resolve())))

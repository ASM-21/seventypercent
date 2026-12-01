"""Results files: the single source of every number quoted in the prose.

Each track writes ``results/<track>.json`` with a provenance label. ``claims.py``
reads only these files, so a figure in README.md or FINDINGS.md cannot exist
without the computation behind it.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
PROVENANCE = {"observed", "resampled", "synthetic"}


def _clean(v):
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if hasattr(v, "item"):
        return _clean(v.item())
    return v


def write(track: str, values: dict, provenance: str, notes: str = "") -> Path:
    if provenance not in PROVENANCE:
        raise ValueError(provenance)
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{track}.json"
    body = {"track": track, "provenance": provenance, "notes": notes, "values": _clean(values)}
    path.write_text(json.dumps(body, indent=1, sort_keys=True) + "\n")
    return path


def load(track: str, root: Path | None = None) -> dict:
    path = (root or RESULTS) / f"{track}.json"
    return json.loads(path.read_text())


def value(key: str, root: Path | None = None):
    """``"track.name"`` -> the stored value."""
    track, name = key.split(".", 1)
    d = load(track, root)
    return d["values"][name]


def provenance(track: str, root: Path | None = None) -> str:
    return load(track, root)["provenance"]


def report(name: str, text: str) -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    p = REPORTS / f"{name}.md"
    p.write_text(text)
    return p

"""Command line: ``seventypercent <command>``.

``fetch`` downloads every pinned source and checks its sha256. Each track
command recomputes its results/ file and its report. ``all`` runs everything
in order, then the prose guard.
"""

from __future__ import annotations

import argparse
import importlib
import sys
import time

TRACKS = {
    "calibration": "calibration",
    "longshot": "longshot",
    "horizon": "horizon",
    "venues": "venues",
    "experts": "experts",
    "correlated": "correlated",
    "audit": "audit",
    "falsify": "falsification",
    "fees": "fees",
    "liquidity": "liquidity",
    "makers": "makers",
    "worldcup": "worldcup",
    "momentum": "momentum",
}


def _track(name: str) -> None:
    t0 = time.time()
    importlib.import_module(f"seventypercent.tracks.{TRACKS[name]}").run()
    print(f"{name}: done in {time.time() - t0:.0f}s")


def _claims() -> int:
    from . import claims

    r = claims.check()
    print(r.render())
    return 0 if r.ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="seventypercent", description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["fetch", *TRACKS, "claims", "all"])
    args = ap.parse_args(argv)
    if args.command == "fetch":
        from .registry import fetch_all

        fetch_all()
        print("pins ok")
        return 0
    if args.command == "claims":
        return _claims()
    if args.command == "all":
        from .registry import fetch_all

        fetch_all()
        for name in TRACKS:
            _track(name)
        return _claims()
    _track(args.command)
    return 0


if __name__ == "__main__":
    sys.exit(main())

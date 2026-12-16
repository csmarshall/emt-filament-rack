"""The sliding clamp: a sleeve that slides along a rail, with one socket at right angles to it.

Modified from emt_5_inch_through_tee.stl by matttheamateur, CC BY-SA 4.0 (see third_party/). The through bore is
opened to THROUGH_BORE, the socket to the connectors' bore, and M3 set screw holes are cut where models/hole_picks.json says.

Usage: uv run python -m tools.make_clamp [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import trimesh

from rack import log as rack_log

log = logging.getLogger("make_clamp")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "connectors" / "emt_sliding_clamp_m3.stl"
SOURCE = "emt_5_inch_through_tee.stl"
THROUGH_BORE = 18.5  # slides on the conduit until the set screws bite


def build(labels: bool = True) -> trimesh.Trimesh:
    """The clamp, in the source STL's frame: through bore along x, socket opening toward +y."""
    from tools import screws  # it imports this module for the bore sizes

    return screws.build("sliding clamp", labels)


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    mesh = build()
    if not mesh.is_watertight:
        raise ValueError("clamp is not watertight")
    mesh.export(args.out)
    log.info("wrote %s", args.out)


if __name__ == "__main__":
    main()

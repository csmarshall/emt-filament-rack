"""The sliding clamp: a sleeve that slides along a rail, with one socket at right angles to it.

Modified from emt_5_inch_through_tee.stl by matttheamateur, CC BY-SA 4.0 (see third_party/). The through bore is
opened to THROUGH_BORE, the socket to the connectors' bore, and the author's side holes are tapped for M3.

Usage: uv run python -m tools.make_clamp [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import trimesh

from rack import connectors
from rack import log as rack_log
from tools import make_bore_coupon as coupon
from tools import make_connectors as mc

log = logging.getLogger("make_clamp")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "connectors" / "emt_sliding_clamp_m3.stl"
SOURCE = "emt_5_inch_through_tee.stl"
THROUGH_BORE = 18.5  # slides on the conduit until the set screws bite


def build(labels: bool = True) -> trimesh.Trimesh:
    """The clamp, in the source STL's frame: through bore along x, socket opening toward +y."""
    source = connectors.load(SOURCE)
    socket = connectors.sockets(source)[0]
    low, high = source.bounds[0][0], source.bounds[1][0]
    axis_yz = (13.0, 13.0)
    ends = [connectors.Socket((side, 0, 0), 18.3, (high - low) / 2 + 1, (float(face), *axis_yz))
            for side, face in ((-1, low), (1, high))]
    cap, _, _ = coupon.source()
    plugs, drills, marks = [], [], []
    holes = 0
    for opening in (socket, *ends):
        for axis, out in mc.set_screw_holes(source, opening):
            wall = mc.wall_end(source, axis, out)
            plugs.append(mc.cylinder(mc.STOCK_HOLE + 0.3, axis + out * (opening.bore / 2 - 0.1), axis + out * wall))
            drills += mc.screw_cutters(axis, out, opening.bore, wall)
            holes += 1
            if labels:
                marks.append(mc.screw_mark(opening, source, axis, out))
    bores = [mc.bore_cutter(cap, socket)]
    for end in ends:
        through = coupon.cutter(cap, end.depth, THROUGH_BORE)
        through.apply_translation([0, 0, -cap.bounds[1][2]])
        through.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], end.direction))
        through.apply_translation(end.axis_point)
        bores.append(through)
    log.info("%d set screw holes", holes)
    filled = trimesh.boolean.union([source, *plugs], engine="manifold")
    return trimesh.boolean.difference([filled, *bores, *drills, *marks], engine="manifold")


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

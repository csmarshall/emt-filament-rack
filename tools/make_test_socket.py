"""The author's test socket with one set screw hole per side, to pick the M3 pilot size.

Modified from emt_5_inch_test_cap.stl by matttheamateur, CC BY-SA 4.0 (see third_party/). Holes sit where the
author's connectors have theirs. Dimples beside each hole count 1 to 4, matching HOLES in order.

Usage: uv run python -m tools.make_test_socket [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import numpy as np
import trimesh

from rack import connectors
from rack import log as rack_log

log = logging.getLogger("test_socket")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "test_socket_m3.stl"
# Modelled diameters. Three M3 pilots, then the connectors' own hole size as the comparison.
HOLES = (2.5, 2.7, 2.9, 3.48)
HOLE_DEPTH = 13.0  # from the mouth, as on the connectors
DOT_D = 1.4
DOT_DEPTH = 0.8
DOT_PITCH = 3.0
DOT_SETBACK = 6.0  # dimple row, further from the mouth than the hole
SIDES = ((1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1))  # the cap's mouth faces -y


def cylinder(diameter: float, start: np.ndarray, end: np.ndarray) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius=diameter / 2, segment=np.array([start, end]), sections=96)


def build() -> trimesh.Trimesh:
    """The drilled and dimpled test socket, in the source STL's frame."""
    cap = connectors.load("emt_5_inch_test_cap.stl")
    socket = connectors.sockets(cap)[0]
    mouth = np.array(socket.axis_point)
    axis = mouth + np.array([0, HOLE_DEPTH, 0])
    cuts = []
    for count, (diameter, side) in enumerate(zip(HOLES, SIDES, strict=True), 1):
        out = np.array(side, dtype=float)
        cuts.append(cylinder(diameter, axis, axis + out * 20))
        face = axis + out * (float(np.dot(out, cap.bounds[1 if sum(side) > 0 else 0] - axis)))
        across = np.cross([0, 1, 0], out)
        for i in range(count):
            dot = face + np.array([0, DOT_SETBACK, 0]) + across * (i - (count - 1) / 2) * DOT_PITCH
            cuts.append(cylinder(DOT_D, dot - out * DOT_DEPTH, dot + out))
        log.debug("side %s: %.2f mm hole, %d dimples", side, diameter, count)
    return trimesh.boolean.difference([cap, *cuts], engine="manifold")


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    mesh = build()
    mesh.export(args.out)
    log.info("wrote %s (watertight=%s, holes %s mm)", args.out, mesh.is_watertight, HOLES)


if __name__ == "__main__":
    main()

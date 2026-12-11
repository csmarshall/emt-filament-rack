"""The author's test socket with one set screw hole per side, to pick the M3 pilot size.

Modified from emt_5_inch_test_cap.stl by matttheamateur, CC BY-SA 4.0 (see third_party/). Holes sit where the
author's connectors have theirs. Each hole's diameter is engraved below it.

Usage: uv run python -m tools.make_test_socket [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import cadquery as cq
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
LABEL_SIZE = 6.0  # text height
LABEL_DEPTH = 0.8
LABEL_SETBACK = 7.0  # below the hole as the socket stands, mouth up
UP = (0.0, -1.0, 0.0)  # toward the mouth
SIDES = ((1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1))  # the cap's mouth faces -y


def cylinder(diameter: float, start: np.ndarray, end: np.ndarray) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius=diameter / 2, segment=np.array([start, end]), sections=96)


def label(text: str, centre: np.ndarray, out: np.ndarray) -> trimesh.Trimesh:
    """Cutter for engraved text on the face at `centre`, readable from outside with the mouth up."""
    plane = cq.Plane(origin=cq.Vector(*(centre - out * LABEL_DEPTH)), xDir=cq.Vector(*np.cross(UP, out)),
                     normal=cq.Vector(*out))
    solid = cq.Workplane(plane).text(text, LABEL_SIZE, LABEL_DEPTH + 1, kind="bold", combine=False).val()
    assert isinstance(solid, cq.Shape)
    verts, faces = solid.tessellate(0.01, 0.1)
    return trimesh.Trimesh([v.toTuple() for v in verts], faces)


def build() -> trimesh.Trimesh:
    """The drilled and labelled test socket, in the source STL's frame."""
    cap = connectors.load("emt_5_inch_test_cap.stl")
    socket = connectors.sockets(cap)[0]
    mouth = np.array(socket.axis_point)
    axis = mouth + np.array([0, HOLE_DEPTH, 0])
    cuts = []
    for diameter, side in zip(HOLES, SIDES, strict=True):
        out = np.array(side, dtype=float)
        cuts.append(cylinder(diameter, axis, axis + out * 20))
        face = axis + out * float(np.dot(out, cap.bounds[1 if sum(side) > 0 else 0] - axis))
        cuts.append(label(f"{diameter:.1f}", face + np.array([0, LABEL_SETBACK, 0]), out))
        log.debug("side %s: %.2f mm hole", side, diameter)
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

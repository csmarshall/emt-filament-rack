"""The author's test socket with one set screw hole per side, to pick the M3 pilot size.

Modified from emt_5_inch_test_cap.stl by matttheamateur, CC BY-SA 4.0 (see third_party/). Holes sit where the
author's connectors have theirs. Each hole's diameter is engraved below it; the modelled thread says M3.

Usage: uv run python -m tools.make_test_socket [--out FILE]
"""
import argparse
import functools
import logging
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh

from rack import connectors
from rack import log as rack_log
from tools.make_insert_ref import SINK, helical_ridge

log = logging.getLogger("test_socket")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "test_socket_m3.stl"
# Modelled diameters of three plain pilot holes the set screw threads itself into; the fourth side is a modelled thread.
HOLES = (2.5, 2.7, 2.9)
M3_PITCH = 0.5
M3_CLEARANCE = 0.2  # added to both thread diameters to allow for the print closing up; a guess
M3_MAJOR_D = 3.0 + M3_CLEARANCE
M3_MINOR_D = 3.0 - 1.0825 * M3_PITCH + M3_CLEARANCE
HOLE_DEPTH = 13.0  # from the mouth, as on the connectors
LABEL_SIZE = 6.0  # text height
LABEL_DEPTH = 0.8
LABEL_SETBACK = 7.0  # below the hole as the socket stands, mouth up
UP = (0.0, -1.0, 0.0)  # toward the mouth
SIDES = ((1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1))  # the cap's mouth faces -y


def cylinder(diameter: float, start: np.ndarray, end: np.ndarray) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius=diameter / 2, segment=np.array([start, end]), sections=96)


def label(text: str, centre: np.ndarray, out: np.ndarray, up: tuple[float, float, float] = UP) -> trimesh.Trimesh:
    """Cutter for engraved text on the face at `centre`, readable from outside with `up` pointing up the page."""
    plane = cq.Plane(origin=cq.Vector(*(centre - out * LABEL_DEPTH)), xDir=cq.Vector(*np.cross(up, out)),
                     normal=cq.Vector(*out))
    solid = cq.Workplane(plane).text(text, LABEL_SIZE, LABEL_DEPTH + 1, kind="bold", combine=False).val()
    assert isinstance(solid, cq.Shape)
    verts, faces = solid.tessellate(0.01, 0.1)
    return trimesh.Trimesh([v.toTuple() for v in verts], faces)


@functools.cache
def thread_groove(length: float) -> trimesh.Trimesh:
    """The helical groove along +z from the origin. Slow to build (about 40 s), so built once per length; copy before use."""
    base = M3_PITCH * 0.875
    teeth = ((0.0, M3_MINOR_D / 2 - SINK), (base / 2, M3_MAJOR_D / 2), (base, M3_MINOR_D / 2 - SINK))
    ridge = helical_ridge(0.0, length, M3_PITCH, lambda _z, _angle: teeth)
    verts, faces = ridge.tessellate(0.01, 0.1)
    return trimesh.Trimesh([v.toTuple() for v in verts], faces)


def thread_cutter(start: np.ndarray, out: np.ndarray, length: float) -> list[trimesh.Trimesh]:
    """Core and helical groove that leave a right-hand M3 thread from `start` along `out`."""
    groove = thread_groove(length).copy()
    groove.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], out))
    groove.apply_translation(start)
    return [cylinder(M3_MINOR_D, start, start + out * length), groove]


def build() -> trimesh.Trimesh:
    """The drilled and labelled test socket, in the source STL's frame."""
    cap = connectors.load("emt_5_inch_test_cap.stl")
    socket = connectors.sockets(cap)[0]
    mouth = np.array(socket.axis_point)
    axis = mouth + np.array([0, HOLE_DEPTH, 0])
    cuts = []
    for diameter, side in zip((*HOLES, None), SIDES, strict=True):
        out = np.array(side, dtype=float)
        if diameter is None:
            cuts += thread_cutter(axis + out * 7, out, 8.0)  # from inside the bore to past the face
        else:
            cuts.append(cylinder(diameter, axis, axis + out * 20))
        face = axis + out * float(np.dot(out, cap.bounds[1 if sum(side) > 0 else 0] - axis))
        text = "M3" if diameter is None else f"{diameter:.1f}"
        cuts.append(label(text, face + np.array([0, LABEL_SETBACK, 0]), out))
        log.debug("side %s: %s", side, text)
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
    log.info("wrote %s (watertight=%s, holes %s mm and M3 thread)", args.out, mesh.is_watertight, HOLES)


if __name__ == "__main__":
    main()

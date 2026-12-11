"""Bore ladder: short sockets a hair bigger than the author's 18.00 mm, to pick the conduit fit.

Usage: uv run python -m tools.make_bore_coupon [--profiles DIR] [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import cadquery as cq
import trimesh

from rack import log as rack_log
from tools import make_test_print as plate

log = logging.getLogger("bore_coupon")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "bore_coupon_U1_ASA.3mf"
BORES = (18.1, 18.2, 18.3, 18.4)
CELL = 26.0  # the connectors' outer size, so the wall flexes about the same
HEIGHT = 15.0
CHAMFER = 0.4  # on the bed face, so first-layer spread does not narrow the bore
LABEL_SIZE = 6.0
LABEL_DEPTH = 0.8


def build() -> cq.Shape:
    """One strip, a bore per cell, each diameter engraved on the front face."""
    width = CELL * len(BORES)
    part = cq.Workplane("XY").box(width, CELL, HEIGHT, centered=(False, True, False))
    for i, bore in enumerate(BORES):
        x = CELL * (i + 0.5)
        hole = cq.Solid.makeCylinder(bore / 2, HEIGHT, cq.Vector(x, 0, 0))
        lead = cq.Solid.makeCone(bore / 2 + CHAMFER, bore / 2, CHAMFER, cq.Vector(x, 0, 0))
        face = cq.Plane(origin=(x, -CELL / 2 + LABEL_DEPTH, HEIGHT / 2), xDir=(1, 0, 0), normal=(0, -1, 0))
        text = cq.Workplane(face).text(f"{bore:.1f}", LABEL_SIZE, LABEL_DEPTH + 1, kind="bold", combine=False)
        part = part.cut(hole).cut(lead).cut(text)
    shape = part.val()
    assert isinstance(shape, cq.Shape)
    return shape


def mesh() -> trimesh.Trimesh:
    """The strip as a triangle mesh, centred on the origin and resting on z=0."""
    verts, faces = build().tessellate(0.01, 0.1)
    out = trimesh.Trimesh([v.toTuple() for v in verts], faces)
    out.apply_translation([-out.bounds.mean(axis=0)[0], 0, 0])
    return out


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", type=Path, default=plate.APP_PROFILES, help="Snapmaker profile folder")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    part = mesh()
    if not part.is_watertight:
        raise ValueError("bore coupon is not watertight")
    plate.write_plate([("bore_coupon", part, (135.0, 135.0))], args.profiles, args.out)
    log.info("bores %s mm", BORES)


if __name__ == "__main__":
    main()

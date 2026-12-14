"""A short length of horizontal socket with M3 threads of growing size through its roof, printed as the connectors are.

Set screw holes through the roof of a sideways bore printed undersized; this finds how much wider they need to be.
Each roof hole is labelled with the extra diameter. The hole in the side wall is the current size, as a control.

Usage: uv run python -m tools.make_top_hole_coupon [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import numpy as np
import trimesh

from rack import log as rack_log
from tools import make_connectors as mc
from tools.make_test_socket import M3_MAJOR_D, label

log = logging.getLogger("top_hole_coupon")

OUT = Path(__file__).resolve().parent.parent / "models" / "top_hole_coupon.stl"
SIDE = 26.0  # the connectors' arm section, so the wall over the bore is the same
LENGTH = 52.0
EXTRAS = (0.0, 0.15, 0.3, 0.45)  # mm added to the thread's diameters
HOLE_X = (-19.5, -6.5, 6.5, 19.5)
SIDE_HOLE_X = 0.0
LABEL_Y = 8.0


def roof_thread(x: float, extra: float) -> list[trimesh.Trimesh]:
    """An M3 thread cutter going up through the roof at `x`, `extra` mm wider across."""
    return mc.screw_cutters(np.array([x, 0.0, SIDE / 2]), np.array([0.0, 0.0, 1.0]), mc.BORE, SIDE / 2, (M3_MAJOR_D + extra) / M3_MAJOR_D)


def build() -> trimesh.Trimesh:
    """The coupon, standing as it prints: bore along x, bottom at z = 0."""
    body = trimesh.creation.box([LENGTH, SIDE, SIDE])
    body.apply_translation([0, 0, SIDE / 2])
    cuts = [mc.cylinder(mc.BORE, np.array([-LENGTH, 0, SIDE / 2]), np.array([LENGTH, 0, SIDE / 2]))]
    for x, extra in zip(HOLE_X, EXTRAS, strict=True):
        cuts += roof_thread(x, extra)
        text = f"{extra:.2f}".lstrip("0") if extra else "0"
        cuts.append(label(text, np.array([x, LABEL_Y, SIDE]), np.array([0.0, 0.0, 1.0]), up=(0.0, 1.0, 0.0)))
    side = np.array([0.0, -1.0, 0.0])
    cuts += mc.screw_cutters(np.array([SIDE_HOLE_X, 0.0, SIDE / 2]), side, mc.BORE, SIDE / 2)
    return trimesh.boolean.difference([body, *cuts], engine="manifold")


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    build().export(args.out)
    log.info("wrote %s", args.out)


if __name__ == "__main__":
    main()

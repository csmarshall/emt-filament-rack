"""M3 hole size coupon for the Snapmaker U1: plain holes of several sizes plus the current modelled thread, in each orientation.

Three bars with a 13 mm hole length, as on the connectors: holes straight up, holes along Y and holes along X.
Each hole is engraved with its diameter in mm; "T" is the modelled thread the connectors use where a hole prints upright (sideways holes are self-tap, #46). Try an M3 screw in each.

Usage: uv run python -m tools.make_hole_coupon [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import numpy as np
import trimesh

from rack import log as rack_log
from tools import make_connector_plate as test_plate
from tools import make_test_print as plate
from tools.make_test_socket import cylinder, label, thread_cutter

log = logging.getLogger("hole_coupon")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "hole_size_coupon_U1_ASA.3mf"
SIZES = (2.3, 2.4, 2.5, 2.6, 2.7, 2.8)  # plain hole diameters; the seventh hole is the modelled thread
PITCH = 9.0
DEPTH = 13.0  # hole length, as on the connectors
LENGTH = PITCH * (len(SIZES) + 1)
TALL = 18.0  # room beside or above each hole for its label
SECTIONS = 96


def bar(axis: str) -> trimesh.Trimesh:
    """One bar, resting on z=0 and centred in x and y, with its holes along `axis` (z, y or x) and engraved sizes."""
    box = trimesh.creation.box(extents=(LENGTH, DEPTH, TALL) if axis == "y" else (LENGTH, TALL, DEPTH) if axis == "z" else (DEPTH, LENGTH, TALL))
    box.apply_translation(box.extents / 2)
    names = [f"{d:.1f}" for d in SIZES] + ["T"]
    cuts = []
    for n, text in enumerate(names):
        along = PITCH * (n + 0.5)
        if axis == "z":
            start, out, face, up = np.array([along, 5.0, 0.0]), np.array([0, 0, 1.0]), np.array([along, 13.0, DEPTH]), (0.0, 1.0, 0.0)
            start[2] = -1.0
        elif axis == "y":
            start, out, face, up = np.array([along, -1.0, 5.0]), np.array([0, 1.0, 0]), np.array([along, 0.0, 13.0]), (0.0, 0.0, 1.0)
        else:
            start, out, face, up = np.array([-1.0, along, 5.0]), np.array([1.0, 0, 0]), np.array([0.0, along, 13.0]), (0.0, 0.0, 1.0)
        if text == "T":
            cuts += thread_cutter(start, out, DEPTH + 2)
        else:
            cuts.append(cylinder(float(text), start, start + out * (DEPTH + 2)))
        text_out = out if axis == "z" else -out  # the label goes on the top face (z) or the face the holes open on
        cuts.append(label(text, face, text_out, up))  # type: ignore[arg-type]
    mesh = trimesh.boolean.difference([box, *cuts], engine="manifold")
    centre = mesh.bounds.mean(axis=0)
    mesh.apply_translation([-centre[0], -centre[1], -mesh.bounds[0][2]])
    return mesh


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", type=Path, default=plate.APP_PROFILES, help="Snapmaker profile folder")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    parts = [("holes_up_z", bar("z"), (100.0, 60.0)), ("holes_along_y", bar("y"), (100.0, 130.0)),
             ("holes_along_x", bar("x"), (190.0, 120.0))]
    for name, mesh, _ in parts:
        if not mesh.is_watertight:
            raise ValueError(f"{name} is not watertight")
    plate.write_plate(parts, args.profiles, args.out, test_plate.OVERRIDES)


if __name__ == "__main__":
    main()

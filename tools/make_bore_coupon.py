"""Bore ladder: four shortened copies of the author's test socket, bores a hair bigger than 18.00 mm, in one strip.

Modified from emt_5_inch_test_cap.stl by matttheamateur, CC BY-SA 4.0 (see third_party/). Outer shape and the rounded
mouth are the author's; the socket is shortened, the bore opened up and its size engraved on the front.

Usage: uv run python -m tools.make_bore_coupon [--profiles DIR] [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh

from rack import connectors
from rack import log as rack_log
from tools import make_test_print as plate

log = logging.getLogger("bore_coupon")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "bore_coupon_U1_ASA.3mf"
BORES = (18.1, 18.2, 18.3, 18.4)
SOURCE_BORE = 18.0
DEPTH = 15.0  # socket depth; the author's is 26
SPLICE = 6.0  # height above the base where the straight middle is taken out
LEAD_IN_END = 2.5  # below this depth the author's bore is straight
LABEL_SIZE = 6.0
LABEL_DEPTH = 0.8


def source() -> tuple[trimesh.Trimesh, float, float]:
    """The author's test cap standing mouth up and centred, with its cell width and socket depth."""
    cap = connectors.load("emt_5_inch_test_cap.stl").copy()
    depth = connectors.sockets(cap)[0].depth
    cap.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
    centre = cap.bounds.mean(axis=0)
    cap.apply_translation([-centre[0], -centre[1], -cap.bounds[0][2]])
    return cap, float(cap.extents[0]), depth


def radius_at(mesh: trimesh.Trimesh, x: float, depth: float) -> float:
    """Distance from the bore axis at `x` to the wall, `depth` below the mouth."""
    origin = np.array([x, 0, mesh.bounds[1][2] - depth])
    hits = mesh.ray.intersects_location([origin], [[1, 0, 0]])[0]
    return float(min(np.linalg.norm(h - origin) for h in hits))


def cutter(cap: trimesh.Trimesh, depth: float, bore: float) -> trimesh.Trimesh:
    """Solid of revolution: the author's bore and mouth, moved out to `bore`."""
    top = cap.bounds[1][2]
    extra = (bore - SOURCE_BORE) / 2
    samples = [(radius_at(cap, 0, d) + extra, top - d) for d in np.arange(0.01, LEAD_IN_END, 0.05)]
    first = samples[0][0]
    profile = [(0, top - depth), (bore / 2, top - depth), *reversed(samples), (first, top + 1), (0, top + 1)]
    return trimesh.creation.revolve(np.array(profile), sections=192)


def shorten(part: trimesh.Trimesh, by: float) -> trimesh.Trimesh:
    """Take `by` mm out of the straight middle, keeping the base and the mouth."""
    def slab(low: float, high: float) -> trimesh.Trimesh:
        return trimesh.creation.box(bounds=[[-50, -50, low], [50, 50, high]])

    base = trimesh.boolean.intersection([part, slab(-1, SPLICE)], engine="manifold")
    mouth = trimesh.boolean.intersection([part, slab(SPLICE + by, 100)], engine="manifold")
    mouth.apply_translation([0, 0, -by])
    return trimesh.boolean.union([base, mouth], engine="manifold")


def label(text: str, face: float, height: float) -> trimesh.Trimesh:
    """Cutter for engraved text on the front face."""
    plane = cq.Plane(origin=(0, face + LABEL_DEPTH, height), xDir=(1, 0, 0), normal=(0, -1, 0))
    solid = cq.Workplane(plane).text(text, LABEL_SIZE, LABEL_DEPTH + 1, kind="bold", combine=False).val()
    assert isinstance(solid, cq.Shape)
    verts, faces = solid.tessellate(0.01, 0.1)
    return trimesh.Trimesh([v.toTuple() for v in verts], faces)


def mesh() -> trimesh.Trimesh:
    """The strip, centred on the origin and resting on z=0."""
    cap, cell, depth = source()
    sockets = []
    for i, bore in enumerate(BORES):
        part = trimesh.boolean.difference([cap, cutter(cap, depth, bore)], engine="manifold")
        part = shorten(part, depth - DEPTH)
        text = label(f"{bore:.1f}", cap.bounds[0][1], part.bounds[1][2] / 2)
        part = trimesh.boolean.difference([part, text], engine="manifold")
        part.apply_translation([cell * (i + 0.5 - len(BORES) / 2), 0, 0])
        sockets.append(part)
    return trimesh.boolean.union(sockets, engine="manifold")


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
    log.info("bores %s mm, size %s", BORES, part.extents.round(2))


if __name__ == "__main__":
    main()

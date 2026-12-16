"""The rack's two connectors with the bore opened up and the set screw holes tapped for M3.

Modified from matttheamateur's 1/2" EMT connectors, CC BY-SA 4.0 (see third_party/).

Usage: uv run python -m tools.make_connectors [--out DIR]
"""
import argparse
import logging
import math
from pathlib import Path

import numpy as np
import trimesh

from rack import connectors
from rack import log as rack_log
from tools import make_bore_coupon as coupon
from tools.make_test_socket import label, thread_cutter

log = logging.getLogger("make_connectors")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "connectors"
BORE = 18.2  # picked from the bore coupon; a socket already wider is left as it is
THREAD_LEAD = 2.0  # the thread cut starts this far inside the bore, so it runs clean through the wall
# Plain hole for a sideways M3 set screw to tap itself. Measured, not derivable: one coupon bar held at the ~2.75 mm
# that printed for the modelled thread, a second with the same gcode did not, so this starts smaller for margin (#46).
SELF_TAP_D = 2.6
STOCK_HOLE = 3.48  # the author's side hole
MARK_SETBACK = 7.0  # the "M3" sits this far from the hole, toward the connector's centre cube
ARM_AXIS = 13.0  # x and y of the 5-way side sockets' shared centre; the webs are turned about it
WEB_ROOT = 0.35  # the old webs are cut off this far out from the side sockets, clear of the 26.3 mm top socket


def set_screw_holes(mesh: trimesh.Trimesh, socket: connectors.Socket) -> list[tuple[np.ndarray, np.ndarray]]:
    """(centre in the socket's mid-plane, outward direction) of every side hole in a socket.

    Some of the author's holes sit about 1 mm off the socket's centreline, so both coordinates are measured.
    """
    inward = -np.array(socket.direction, float)
    mouth = np.array(socket.axis_point)
    depths, shifts = np.meshgrid(np.arange(8.0, 18.0, 0.1), np.arange(-4.0, 4.0, 0.1))
    depths, shifts = depths.ravel(), shifts.ravel()
    found = []
    for i, sign in [(i, s) for i in range(3) if inward[i] == 0 for s in (1, -1)]:
        out = np.eye(3)[i] * sign
        origins = mouth + np.outer(depths, inward) + np.outer(shifts, np.cross(inward, out))
        through = ~mesh.ray.intersects_any(origins, np.tile(out, (len(depths), 1)))
        if through.any():
            found.append((origins[through].mean(axis=0), out))
    return found


def wall_end(mesh: trimesh.Trimesh, axis: np.ndarray, out: np.ndarray) -> float:
    """How far from the socket axis the wall around a side hole ends."""
    u = np.eye(3)[int(np.argmin(abs(out)))]
    v = np.cross(out, u)
    ends = []
    for angle in np.linspace(0, 2 * np.pi, 24, endpoint=False):
        origin = axis + (u * np.cos(angle) + v * np.sin(angle)) * (STOCK_HOLE / 2 + 0.1)
        hits = mesh.ray.intersects_location([origin], [out])[0]
        distances = sorted(float(np.linalg.norm(h - origin)) for h in hits)
        ends.append(distances[1])  # first hit is the bore wall, the next the outside
    return min(ends)


def cylinder(diameter: float, start: np.ndarray, end: np.ndarray) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius=diameter / 2, segment=np.array([start, end]), sections=96)


def prints_sideways(out: np.ndarray) -> bool:
    """Whether a hole facing `out` runs across the print layers. Parts print in their source frame (z up)."""
    return bool(abs(out[2]) < 1e-6)


def screw_cutters(axis: np.ndarray, out: np.ndarray, bore: float, wall: float) -> list[trimesh.Trimesh]:
    """An M3 hole through the wall of a `bore` socket that ends `wall` from the socket axis.

    A hole that prints upright gets a modelled thread. One that prints sideways gets a plain SELF_TAP_D hole for
    the screw to cut its own thread: with a 0.4 mm nozzle the slicer fills a sideways M3 groove (#46).
    """
    begin = bore / 2 - THREAD_LEAD
    length = math.ceil(wall - begin + 1)  # whole mm, so threaded holes share one groove
    if prints_sideways(out):
        return [cylinder(SELF_TAP_D, axis + out * begin, axis + out * (begin + length))]
    cutters = thread_cutter(np.zeros(3), out, length)
    for cutter in cutters:
        cutter.apply_translation(axis + out * begin)
    return cutters


def bore_cutter(profile_source: trimesh.Trimesh, socket: connectors.Socket) -> trimesh.Trimesh:
    """The coupon's bore and mouth, laid along this socket."""
    cutter = coupon.cutter(profile_source, socket.depth, BORE)
    cutter.apply_translation([0, 0, -profile_source.bounds[1][2]])  # mouth at the origin, socket along -z
    cutter.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], socket.direction))
    cutter.apply_translation(socket.axis_point)
    return cutter


def screw_mark(opening: connectors.Socket, face: np.ndarray, out: np.ndarray) -> trimesh.Trimesh:
    """Engraved "M3" beside a set screw hole at `face`, readable with the socket mouth up."""
    inward = -np.array(opening.direction, dtype=float)
    return label("M3", face + inward * MARK_SETBACK, out, tuple(-inward))  # type: ignore[arg-type]


def repaired(kind: str, source: trimesh.Trimesh) -> trimesh.Trimesh:
    """The author's mesh with the 5-way's corner webs put right; every other part is returned as it is.

    Three of the four webs are two pieces, 0.3 mm out of line, with a hairline slot between them that prints as a
    failure. The fourth is one solid plate, so it is turned into the other three corners.
    """
    if kind != "5-way":
        return source
    quadrant = trimesh.creation.box(bounds=np.array([[-60, -60, -10], [0, 0, 70]]))
    good = trimesh.boolean.intersection([source, quadrant], engine="manifold")
    old = trimesh.creation.box(bounds=np.array([[-60, -60, -10], [-WEB_ROOT, -WEB_ROOT, 70]]))
    cuts, webs = [], []
    for turns in (1, 2, 3):
        turn = trimesh.transformations.rotation_matrix(turns * math.pi / 2, [0, 0, 1], [ARM_AXIS, ARM_AXIS, 0])
        cuts.append(old.copy().apply_transform(turn))
        webs.append(good.copy().apply_transform(turn))
    stripped = trimesh.boolean.difference([source, *cuts], engine="manifold")
    return trimesh.boolean.union([stripped, *webs], engine="manifold")


def build(kind: str, labels: bool = True) -> trimesh.Trimesh:
    """One finished connector, in the source STL's frame."""
    from tools import screws  # it imports this module for the cutters

    return screws.build(kind, labels)


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    args.out.mkdir(parents=True, exist_ok=True)
    for kind in connectors.FILES:
        mesh = build(kind)
        if not mesh.is_watertight:
            raise ValueError(f"{kind} is not watertight")
        path = args.out / f"emt_{kind.replace(' ', '_').replace('-', '_')}_m3.stl"
        mesh.export(path)
        log.info("wrote %s", path)


if __name__ == "__main__":
    main()

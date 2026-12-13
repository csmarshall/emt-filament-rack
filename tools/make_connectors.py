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
STOCK_HOLE = 3.48  # the author's side hole
MARK_SETBACK = 7.0  # the "M3" sits this far from the hole, toward the connector's centre cube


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


def screw_cutters(axis: np.ndarray, out: np.ndarray, bore: float, wall: float) -> list[trimesh.Trimesh]:
    """A modelled M3 thread through the wall of a `bore` socket that ends `wall` from the socket axis."""
    start = bore / 2 - THREAD_LEAD
    return thread_cutter(axis + out * start, out, math.ceil(wall - start + 1))  # whole mm, so holes share one groove


def bore_cutter(profile_source: trimesh.Trimesh, socket: connectors.Socket) -> trimesh.Trimesh:
    """The coupon's bore and mouth, laid along this socket."""
    cutter = coupon.cutter(profile_source, socket.depth, BORE)
    cutter.apply_translation([0, 0, -profile_source.bounds[1][2]])  # mouth at the origin, socket along -z
    cutter.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], socket.direction))
    cutter.apply_translation(socket.axis_point)
    return cutter


def screw_mark(opening: connectors.Socket, source: trimesh.Trimesh, axis: np.ndarray, out: np.ndarray) -> trimesh.Trimesh:
    """Engraved "M3" beside a set screw hole, on the face it leaves, readable with the socket mouth up."""
    inward = -np.array(opening.direction, dtype=float)
    face = axis + out * wall_end(source, axis, out)
    return label("M3", face + inward * MARK_SETBACK, out, tuple(-inward))  # type: ignore[arg-type]


def build(kind: str, labels: bool = True) -> trimesh.Trimesh:
    """One modified connector, in the source STL's frame."""
    source = connectors.load(connectors.FILES[kind])
    cap, _, _ = coupon.source()
    plugs, drills, bores, marks = [], [], [], []
    holes = 0
    for socket in connectors.kind_sockets(kind):
        bores.append(bore_cutter(cap, socket))
        for axis, out in set_screw_holes(source, socket):
            wall = wall_end(source, axis, out)
            plugs.append(cylinder(STOCK_HOLE + 0.3, axis + out * (socket.bore / 2 - 0.1), axis + out * wall))
            drills += screw_cutters(axis, out, socket.bore, wall)
            holes += 1
            if labels:
                marks.append(screw_mark(socket, source, axis, out))
    log.info("%s: %d sockets, %d set screw holes", kind, len(bores), holes)
    filled = trimesh.boolean.union([source, *plugs], engine="manifold")
    return trimesh.boolean.difference([filled, *bores, *drills, *marks], engine="manifold")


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

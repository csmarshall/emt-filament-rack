"""Read socket geometry from the connector STLs and place them in the rack."""
import itertools
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
import trimesh

from rack.model import Direction

log = logging.getLogger(__name__)

STL_DIR = Path(__file__).resolve().parent.parent / "third_party" / "matttheamateur-emt-connectors"
FILES = {"tee": "emt_5_inch_tee.stl", "elbow": "emt_5_inch_elbow.stl", "3-way": "emt_5_inch_3_way.stl", "4-way tee": "emt_5_inch_4_way_tee.stl", "5-way": "emt-5-inch-5-way.stl"}


@dataclass(frozen=True)
class Socket:
    """One blind socket: the direction its mouth faces, its bore and depth, and a point on its axis."""

    direction: Direction
    bore: float
    depth: float
    axis_point: tuple[float, float, float]


@cache
def load(name: str) -> trimesh.Trimesh:
    """Load one connector STL by file name."""
    return trimesh.load_mesh(STL_DIR / name)


def sockets(mesh: trimesh.Trimesh, probe: float = 5.0) -> list[Socket]:
    """Find blind sockets: round sections `probe` mm inside each bounding face, then a ray down each to its floor."""
    found = []
    lo, hi = mesh.bounds
    for axis, sign in itertools.product(range(3), (-1, 1)):
        face = hi[axis] if sign > 0 else lo[axis]
        normal = np.eye(3)[axis]
        section = mesh.section(plane_origin=normal * (face - sign * probe), plane_normal=normal)
        if section is None:
            continue
        others = [i for i in range(3) if i != axis]
        for loop in section.discrete:
            q = loop[:, others]
            a = np.c_[2 * q, np.ones(len(q))]
            sol = np.linalg.lstsq(a, (q**2).sum(1), rcond=None)[0]
            radius = np.sqrt(sol[2] + (sol[:2] ** 2).sum())
            if not 8 < radius < 10 or np.linalg.norm(q - sol[:2], axis=1).std() > 0.05:
                continue
            origin = np.zeros(3)
            origin[others] = sol[:2]
            origin[axis] = face + sign
            hits = mesh.ray.intersects_location([origin], [-sign * normal])[0]
            if not len(hits):
                continue  # open all the way through
            depth = float(min(abs(face - h[axis]) for h in hits))
            if depth < probe:
                continue
            direction = tuple(int(v) for v in sign * normal)
            point = origin.copy()
            point[axis] = face
            found.append(Socket((direction[0], direction[1], direction[2]), float(2 * radius), depth, (float(point[0]), float(point[1]), float(point[2]))))
    return found


def centre(found: list[Socket]) -> np.ndarray:
    """Centre of the connector's cube: where the socket axes cross."""
    out = np.zeros(3)
    for k in range(3):
        out[k] = np.mean([s.axis_point[k] for s in found if s.direction[k] == 0])
    return out


def rotations() -> list[np.ndarray]:
    """The 24 proper rotations of a cube (no mirrors)."""
    out = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((-1, 1), repeat=3):
            m = np.zeros((3, 3))
            m[range(3), perm] = signs
            if np.linalg.det(m) > 0:
                out.append(m)
    return out


@cache
def kind_sockets(kind: str) -> tuple[Socket, ...]:
    """Sockets of a connector kind, read from its STL."""
    return tuple(sockets(load(FILES[kind])))


def placement(kind: str, needed: set[Direction], position: tuple[float, float, float]) -> np.ndarray:
    """4x4 transform putting a connector at `position` with a socket facing every direction in `needed`."""
    found = list(kind_sockets(kind))
    for rotation in rotations():
        faces = {tuple(int(v) for v in rotation @ s.direction) for s in found}
        if needed <= faces:
            t = np.eye(4)
            t[:3, :3] = rotation
            t[:3, 3] = np.array(position) - rotation @ centre(found)
            log.debug("%s at %s covers %s", kind, position, sorted(needed))
            return t
    raise ValueError(f"{kind} cannot cover {sorted(needed)}")

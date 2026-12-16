"""The sliding clamp made from the author's through tee."""
import numpy as np

from tools import make_clamp as clamp
from tools import make_connectors as mc

AXIS = np.array([0.0, 13.0, 13.0])  # a point on the through bore; it runs along x
SOCKET = np.array([13.0, 0.0, 13.0])  # a point on the socket axis; it opens toward +y at y=52


def width(mesh, at: np.ndarray, direction: np.ndarray) -> float:
    hits = mesh.ray.intersects_location([at], [direction])[0]
    return 2 * float(min(np.linalg.norm(h - at) for h in hits))


def test_clamp() -> None:
    mesh = clamp.build()
    assert mesh.is_watertight and len(mesh.split()) == 1
    across = np.array([0.0, 1.0, 1.0]) / np.sqrt(2)  # clear of the side holes
    for x in (-23.0, -3.0, 30.0, 49.0):
        assert abs(width(mesh, AXIS + [x, 0, 0], across) - clamp.THROUGH_BORE) < 0.05, x
    diagonal = np.array([1.0, 0.0, 1.0]) / np.sqrt(2)
    assert abs(width(mesh, SOCKET + [0, 47, 0], diagonal) - mc.BORE) < 0.05
    floor = mesh.ray.intersects_location([SOCKET + [0, 45, 0]], [[0, -1, 0]])[0]
    assert abs(floor[:, 1].max() - 26.0) < 0.1  # 13 mm from the through axis, as in a connector

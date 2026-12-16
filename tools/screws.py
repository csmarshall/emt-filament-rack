"""The finished connectors and clamp: the repaired, bored blank with an M3 hole at each picked spot (threaded, or self-tap where it prints sideways), one marked "M3".

The picks come from the page tools/make_hole_picker.py writes, saved as models/hole_picks.json.
"""
import json
from functools import cache
from pathlib import Path

import numpy as np
import trimesh

from rack import connectors
from tools import make_connectors as mc
from tools import make_hole_picker as picker

PICKS = Path(__file__).resolve().parent.parent / "models" / "hole_picks.json"
SIGHTS = 200  # directions tried from a mark to see how open it is


@cache
def picks() -> dict[str, list[str]]:
    """Picked spots per part, as "socket:x,y,z" with x,y,z the direction the hole faces."""
    return json.loads(PICKS.read_text())


def key(spot: dict) -> str:
    """The name the picker page gives a spot."""
    return f"{spot['socket']}:{','.join(map(str, spot['out']))}"


def line(opening: connectors.Socket, spot: dict) -> tuple[np.ndarray, np.ndarray, float]:
    """A spot's point on the socket axis, its outward direction, and how far out the wall ends."""
    inward = -np.array(opening.direction, dtype=float)
    axis = np.array(opening.axis_point) + inward * picker.HOLE_DEPTH
    out = np.array(spot["out"], dtype=float)
    return axis, out, float(np.dot(np.array(spot["point"]) - axis, out))


def openness(mesh: trimesh.Trimesh, point: np.ndarray, out: np.ndarray) -> float:
    """The share of the directions away from a face at `point` in which nothing of the part is in the way."""
    n = np.arange(SIGHTS) + 0.5
    height, turn = n / SIGHTS, n * np.pi * (3 - np.sqrt(5))  # an even spread over the hemisphere
    rays = np.column_stack([np.sqrt(1 - height**2) * np.cos(turn), np.sqrt(1 - height**2) * np.sin(turn), height])
    rays = trimesh.transform_points(rays, trimesh.geometry.align_vectors([0, 0, 1], out))
    return 1 - float(mesh.ray.intersects_any(np.tile(point + out * 0.1, (SIGHTS, 1)), rays).mean())


@cache
def marked(name: str) -> str:
    """The one pick that gets the "M3": the most open to view, a top face winning a tie."""
    mesh, openings = picker.blank(name)
    found = {key(spot): spot for spot in picker.candidates(mesh, openings)}

    def rank(pick: str) -> tuple[float, float, int]:
        opening = openings[found[pick]["socket"]]
        axis, out, wall = line(opening, found[pick])
        place = axis + out * wall - np.array(opening.direction, dtype=float) * mc.MARK_SETBACK
        return round(openness(mesh, place, out), 2), out[2], -found[pick]["socket"]

    return max(picks()[name], key=rank)


def build(name: str, labels: bool = True) -> trimesh.Trimesh:
    """One finished part, in the source STL's frame."""
    mesh, openings = picker.blank(name)
    found = {key(spot): spot for spot in picker.candidates(mesh, openings)}
    cuts = []
    for pick in picks()[name]:
        opening = openings[found[pick]["socket"]]
        axis, out, wall = line(opening, found[pick])
        cuts += mc.screw_cutters(axis, out, opening.bore, wall)
        if labels and pick == marked(name):
            cuts.append(mc.screw_mark(opening, axis + out * wall, out))
    return trimesh.boolean.difference([mesh, *cuts], engine="manifold")

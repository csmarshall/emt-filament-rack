"""The finished connectors and clamp: the repaired, bored blank with an M3 thread at each picked spot.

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


def build(name: str, labels: bool = True) -> trimesh.Trimesh:
    """One finished part, in the source STL's frame."""
    mesh, openings = picker.blank(name)
    found = {key(spot): spot for spot in picker.candidates(mesh, openings)}
    cuts = []
    for pick in picks()[name]:
        opening = openings[found[pick]["socket"]]
        axis, out, wall = line(opening, found[pick])
        cuts += mc.screw_cutters(axis, out, opening.bore, wall)
        if labels:
            cuts.append(mc.screw_mark(opening, axis + out * wall, out))
    return trimesh.boolean.difference([mesh, *cuts], engine="manifold")

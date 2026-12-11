"""The insert reference model, probed point by point: five lobes a side, a lead tooth, 1/4-20 inside, 6.14 hex."""
from functools import cache
from pathlib import Path
from typing import cast

import cadquery as cq
import numpy as np
import trimesh

from tools import make_insert_ref as ref


@cache
def part() -> cq.Solid:
    """The model, built once."""
    shape = ref.insert()
    assert shape.isValid()
    assert len(shape.Solids()) == 1
    return cast(cq.Solid, shape.Solids()[0])


@cache
def surface() -> trimesh.Trimesh:
    """The same model as triangles, which answers "is this point inside" far faster than the exact solid."""
    vertices, triangles = part().tessellate(0.005, 0.1)
    return trimesh.Trimesh([v.toTuple() for v in vertices], triangles)


def solid(radius: float | np.ndarray, angle: float, heights: np.ndarray) -> np.ndarray:
    """Is there metal at each height, at this radius and angle?"""
    radii = np.broadcast_to(radius, heights.shape)
    return surface().contains(np.c_[radii * np.cos(angle), radii * np.sin(angle), heights])


def teeth_up(angle: float, rise: float) -> int:
    """Separate teeth met going up a line `rise` mm off the tapered body."""
    heights = np.arange(0.05, ref.LENGTH, 0.1)
    hits = solid(np.array([ref.core_radius(z) + rise for z in heights]), angle, heights)
    return int(np.sum(hits[1:] & ~hits[:-1]))


def test_five_full_lobes_each_side_with_open_gaps() -> None:
    """Nearly full height five times up each side, blunt off-centre too, bare body between sides."""
    for side in range(4):
        centre = side * np.pi / 2
        assert teeth_up(centre, ref.THREAD_HEIGHT - 0.2) == ref.FULL_TURNS
        assert teeth_up(centre + np.radians(15), ref.THREAD_HEIGHT - 0.2) == ref.FULL_TURNS
        assert teeth_up(centre + np.pi / 4, 0.1) == 0


def test_lead_tooth_is_small_and_low() -> None:
    """One extra low tooth under the first lobe, no taller than its measured rise."""
    _, lead_end, _, pitch = ref.thread_layout()
    near_end = lead_end - np.radians(3)
    assert teeth_up(near_end, 0.25) == 1
    assert teeth_up(near_end, ref.LEAD_RISE + 0.1) == 0
    assert pitch == ref.PITCH
    assert ref.PITCH * (ref.FULL_TURNS - 1) == 12.3


def test_inside_is_quarter_twenty_with_the_measured_hex() -> None:
    """Probe the bore at the thread's crest and root radii, and the hex at its flats and corners."""
    heights = np.arange(4.0, 4.0 + ref.TAP_PITCH, ref.TAP_PITCH / 16)
    assert not solid(ref.TAP_MINOR_D / 2 - 0.05, 0.3, heights).any()
    mid = solid((ref.TAP_MINOR_D + ref.TAP_MAJOR_D) / 4, 0.3, heights)
    assert mid.any() and not mid.all()  # teeth alternate with grooves
    z = np.array([ref.LENGTH - ref.HEX_DEPTH / 2])
    corner = ref.HEX_FLATS / 2 / np.cos(np.pi / 6)
    assert not solid(corner - 0.05, 0.0, z)
    assert solid(ref.HEX_FLATS / 2 + 0.05, np.pi / 6, z)


def test_step_carries_the_hillman_reference(tmp_path: Path) -> None:
    """Part number and product page survive into the file, and it still reads back as one solid."""
    path = tmp_path / "insert.step"
    ref.write_step(part(), path)
    text = path.read_text().replace("\n", "")  # STEP wraps long strings
    assert ref.HILLMAN_REF in text
    assert ref.PRODUCT_URL in text
    assert cq.importers.importStep(str(path)).solids().size() == 1

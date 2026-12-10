"""The insert reference model: four-lobed outer thread, 1/4-20 inside, 6.14 hex."""
from typing import cast

import cadquery as cq
import numpy as np
import pytest

from tools import make_insert_ref as ref


def test_four_lobes_with_open_gaps() -> None:
    """Full 1.66 mm rise in the middle of each lobe, bare body between them."""
    part = ref.insert()
    assert part.isValid()
    assert len(part.Solids()) == 1
    points = np.array([v.toTuple() for v in part.tessellate(0.005, 0.05)[0]])
    radius = np.hypot(points[:, 0], points[:, 1])
    azimuth = np.degrees(np.arctan2(points[:, 1], points[:, 0]))
    rise = radius - np.array([ref.core_radius(z) for z in points[:, 2]])
    for centre in (0, 90, 180, 270):
        at = lambda c: np.abs((azimuth - c + 180) % 360 - 180) < 0.5
        assert rise[at(centre)].max() == pytest.approx(ref.THREAD_HEIGHT, abs=0.03)
        assert rise[at(centre + 45)].max() < 0.05
        assert rise[at(centre + 20)].max() == pytest.approx(ref.THREAD_HEIGHT, abs=0.03)  # blunt: still full height off-centre


def test_inside_is_quarter_twenty_with_the_measured_hex() -> None:
    """Probe the bore at the thread's crest and root radii, and the hex at its flats and corners."""
    part = cast(cq.Solid, ref.insert().Solids()[0])
    solid = lambda r, a, z: part.isInside(cq.Vector(r * np.cos(a), r * np.sin(a), z), 1e-4)
    heights = np.arange(4.0, 4.0 + ref.TAP_PITCH, ref.TAP_PITCH / 16)
    assert not any(solid(ref.TAP_MINOR_D / 2 - 0.05, 0.3, z) for z in heights)
    mid = [solid((ref.TAP_MINOR_D + ref.TAP_MAJOR_D) / 4, 0.3, z) for z in heights]
    assert any(mid) and not all(mid)  # teeth alternate with grooves
    z = ref.LENGTH - ref.HEX_DEPTH / 2
    corner = ref.HEX_FLATS / 2 / np.cos(np.pi / 6)
    assert not solid(corner - 0.05, 0.0, z)
    assert solid(ref.HEX_FLATS / 2 + 0.05, np.pi / 6, z)

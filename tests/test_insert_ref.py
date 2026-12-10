"""The insert reference model's thread is really broken into four lobes."""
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

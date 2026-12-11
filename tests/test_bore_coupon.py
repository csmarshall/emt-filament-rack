import numpy as np

from tools import make_bore_coupon as bc


def test_each_bore_has_its_labelled_size():
    mesh = bc.mesh()
    assert mesh.is_watertight
    for i, bore in enumerate(bc.BORES):
        x = bc.CELL * (i + 0.5 - len(bc.BORES) / 2)
        centre = np.array([x, 0, bc.HEIGHT / 2])
        for direction in ([1, 0, 0], [0, 1, 0]):
            hits = mesh.ray.intersects_location([centre], [direction])[0]
            radius = min(np.linalg.norm(h - centre) for h in hits)
            assert abs(2 * radius - bore) < 0.03, (bore, radius)

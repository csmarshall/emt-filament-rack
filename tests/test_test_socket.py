import numpy as np

from tools import make_test_socket as ts


def test_one_hole_per_side_at_the_stated_size():
    mesh = ts.build()
    assert mesh.is_watertight
    axis = np.array([13.0, ts.HOLE_DEPTH, 13.0])
    for diameter, side in zip(ts.HOLES, ts.SIDES, strict=True):
        out = np.array(side, dtype=float)
        across = np.cross([0, 1, 0], out)
        # A ray just inside the hole's radius leaves the part; one just outside hits the wall.
        origins = [axis + across * (diameter / 2 + d) for d in (-0.1, 0.1)]
        hit = mesh.ray.intersects_any(origins, [out, out])
        assert list(hit) == [False, True], (side, diameter)

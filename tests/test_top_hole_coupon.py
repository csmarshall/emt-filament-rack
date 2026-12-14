import numpy as np

from tools import make_top_hole_coupon as top
from tools.make_test_socket import M3_MAJOR_D, M3_MINOR_D

UP = np.array([0.0, 0.0, 1.0])


def test_roof_holes_grow_by_the_labelled_amount():
    mesh = top.build()
    assert mesh.is_watertight and len(mesh.split()) == 1
    assert np.allclose(mesh.extents, [top.LENGTH, top.SIDE, top.SIDE], atol=0.01)
    assert top.EXTRAS == (0.0, 0.15, 0.3, 0.45)
    for x, extra in zip(top.HOLE_X, top.EXTRAS, strict=True):
        scale = (M3_MAJOR_D + extra) / M3_MAJOR_D
        inside = np.array([x, 0.0, top.SIDE / 2])  # on the bore axis, under the hole
        origins = [inside + [M3_MINOR_D * scale / 2 - 0.08, 0, 0], inside + [M3_MAJOR_D * scale / 2 + 0.08, 0, 0]]
        assert list(mesh.ray.intersects_any(origins, [UP, UP])) == [False, True], extra


def test_one_side_hole_as_a_control():
    mesh = top.build()
    out = np.array([0.0, -1.0, 0.0])
    assert not mesh.ray.intersects_any([[top.SIDE_HOLE_X, 0.0, top.SIDE / 2]], [out])[0]

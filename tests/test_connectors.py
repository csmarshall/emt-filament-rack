import numpy as np
import pytest

from rack import connectors
from tools import make_connectors as mc


@pytest.mark.parametrize("kind", list(connectors.FILES))
def test_bores_and_set_screw_holes(kind):
    source = connectors.load(connectors.FILES[kind])
    mesh = mc.build(kind)
    assert mesh.is_watertight
    assert len(mesh.split()) == 1
    assert mesh.euler_number == source.euler_number  # no hole lost, filled or added
    assert np.allclose(mesh.bounds, source.bounds, atol=0.01)
    for socket in connectors.kind_sockets(kind):
        d = np.array(socket.direction, float)
        mouth = np.array(socket.axis_point)
        across = np.eye(3)[int(np.argmin(abs(d)))]
        # clear of the side holes, at 45 degrees to them
        diagonal = (across + np.cross(d, across)) / np.sqrt(2)
        for depth in (5.0, 20.0):
            origin = mouth - d * depth
            hits = mesh.ray.intersects_location([origin], [diagonal])[0]
            bore = 2 * min(np.linalg.norm(h - origin) for h in hits)
            assert abs(bore - max(mc.BORE, socket.bore)) < 0.05, (socket.direction, depth, bore)
        holes = mc.set_screw_holes(source, socket)
        assert holes
        for axis, out in holes:
            side = np.cross(d, out)
            origins = [axis + side * (mc.SCREW_HOLE / 2 + e) for e in (-0.1, 0.1)]
            assert list(mesh.ray.intersects_any(origins, [out, out])) == [False, True], (socket.direction, out)


@pytest.mark.parametrize("kind", list(connectors.FILES))
def test_every_set_screw_hole_is_marked_m3(kind):
    """The engraving removes a little plastic beside each hole, and adds no hole or growth to the part."""
    plain, marked = mc.build(kind, labels=False), mc.build(kind)
    holes = sum(len(mc.set_screw_holes(connectors.load(connectors.FILES[kind]), s)) for s in connectors.kind_sockets(kind))
    removed = plain.volume - marked.volume
    assert holes * 3 < removed < holes * 40, (removed, holes)  # a few mm3 of engraved letters per hole
    assert marked.is_watertight and marked.euler_number == plain.euler_number

import numpy as np
import pytest

from rack import connectors
from tools import make_connectors as mc
from tools.make_test_socket import M3_MAJOR_D, M3_MINOR_D, M3_PITCH


def assert_m3_thread(mesh, axis, out, side, bore_radius, wall, scale=1.0):
    """Open down the minor diameter, solid outside the major one, and thread teeth between the two."""
    origins = [axis + side * (M3_MINOR_D * scale / 2 - 0.1), axis + side * (M3_MAJOR_D * scale / 2 + 0.1)]
    assert list(mesh.ray.intersects_any(origins, [out, out])) == [False, True], out
    radius = (M3_MINOR_D + M3_MAJOR_D) * scale / 4
    along = np.arange(bore_radius + 0.5, wall - 0.5, 0.05)
    solid = mesh.contains(axis + np.outer(along, out) + side * radius)
    teeth = int((solid[1:] != solid[:-1]).sum()) // 2
    assert teeth >= (along[-1] - along[0]) / M3_PITCH - 1, (out, teeth)


@pytest.mark.parametrize("kind", list(connectors.FILES))
def test_bores(kind):
    source = connectors.load(connectors.FILES[kind])
    mesh = mc.build(kind)
    assert mesh.is_watertight
    assert len(mesh.split()) == 1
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

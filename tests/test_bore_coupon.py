from tools import make_bore_coupon as bc


def test_each_socket_matches_the_authors_but_for_bore_and_depth():
    cap, cell, _ = bc.source()
    mesh = bc.mesh()
    assert mesh.is_watertight
    assert len(mesh.split()) == 1
    for i, bore in enumerate(bc.BORES):
        x = cell * (i + 0.5 - len(bc.BORES) / 2)
        extra = (bore - bc.SOURCE_BORE) / 2
        for d in (0.2, 0.6, 1.2, 8.0, bc.DEPTH - 0.5):
            assert abs(bc.radius_at(mesh, x, d) - bc.radius_at(cap, 0, d) - extra) < 0.05, (bore, d)
        floor = mesh.ray.intersects_location([[x, 0, mesh.bounds[1][2] - 1]], [[0, 0, -1]])[0]
        assert abs(mesh.bounds[1][2] - floor[:, 2].max() - bc.DEPTH) < 0.05

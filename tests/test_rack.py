"""Model counts, STL measurements, and a fit check of the model against the author's meshes."""
import numpy as np
import pytest

from rack import connectors, model
from rack.model import INCH, Params
from tools.make_cut_sheet import ROOT, readme_with_tables, sheet

P = Params()


def test_design_counts() -> None:
    """The numbers in the design brief."""
    assert model.part_counts(P) == {"4-way tee": 20, "5-way": 10, "foot cap": 6}
    assert [(round(r.span / INCH, 6), round(r.cut, 1), r.qty) for r in model.cut_list(P)] == [
        (18, 431.2, 26), (12, 278.8, 18), (8, 177.2, 15), (4, 75.6, 6)]
    assert len(model.pack(P)) == 7
    assert P.level_z(P.shelves) / INCH == pytest.approx(58.5, abs=0.05)


def test_sticks_never_overfilled() -> None:
    """Pieces plus kerfs fit the stick, and no piece is lost."""
    sticks = model.pack(P)
    assert all(sum(s) + (len(s) - 1) * P.kerf <= P.stick for s in sticks)
    assert sum(len(s) for s in sticks) == len(model.pipes(P))


def test_other_designs() -> None:
    """One bay has no middle posts; bad inputs are refused."""
    assert model.part_counts(Params(bays=1))["5-way"] == 0
    with pytest.raises(ValueError):
        Params(pitch=20.0)


@pytest.mark.parametrize(("kind", "count", "bores"), [("4-way tee", 4, [18.0] * 4), ("5-way", 5, [18.0] * 4 + [18.3])])
def test_stl_sockets(kind: str, count: int, bores: list[float]) -> None:
    """Socket count, bore and depth as measured from the STLs."""
    found = connectors.kind_sockets(kind)
    assert len(found) == count
    assert sorted(s.bore for s in found) == pytest.approx(bores, abs=0.05)
    assert all(25.9 <= s.depth <= 26.4 for s in found)


def test_conduit_seats_in_every_socket() -> None:
    """Just past each cut end is plastic (the seat) and just before it is empty bore, in the placed author mesh."""
    needed, used = model.socket_directions(P), model.directions(P)
    meshes = {}
    for node in model.nodes(P):
        mesh = connectors.load(connectors.FILES[model.connector_kind(P, node)]).copy()
        mesh.apply_transform(connectors.placement(model.connector_kind(P, node), needed[node], P.position(node)))
        meshes[node] = mesh
    for node, mesh in meshes.items():
        origin = np.array(P.position(node))
        for d in used[node]:
            seat = origin + np.array(d) * P.cube / 2
            assert mesh.contains([seat - np.array(d) * 0.5])[0], (node, d)
            assert not mesh.contains([seat + np.array(d) * 0.5])[0], (node, d)


def test_spare_sockets_point_up() -> None:
    """On the top level the only unused socket faces up, as the docs say."""
    needed, used = model.socket_directions(P), model.directions(P)
    for node in model.nodes(P):
        assert needed[node] - used[node] <= {(0, 0, 1)}
        assert len(needed[node]) == len(connectors.kind_sockets(model.connector_kind(P, node)))


def test_wrong_connector_is_rejected() -> None:
    """A 4-way tee cannot serve a middle post."""
    with pytest.raises(ValueError):
        connectors.placement("4-way tee", model.directions(P)[(1, 0, 1)], (0, 0, 0))


def test_committed_docs_match_model() -> None:
    """Regenerate with `uv run python -m tools.make_cut_sheet`."""
    assert (ROOT / "docs" / "CUT_SHEET.md").read_text() == sheet(P)
    readme = (ROOT / "README.md").read_text()
    assert readme == readme_with_tables(readme, P)

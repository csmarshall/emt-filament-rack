"""Model counts, STL measurements, and a fit check of the model against the author's meshes."""
import numpy as np
import pytest

from rack import connectors, model
from rack.model import INCH, Params
from tools.make_cut_sheet import ROOT, readme_with_tables, sheet
from tools.make_diagrams import scad

P = Params()


def test_design_counts() -> None:
    """The numbers in the design brief, with the depth rails changed to a 6 inch cut."""
    assert model.part_counts(P) == {"4-way tee": 20, "5-way": 10, "foot cap": 6}
    assert [(round(r.span / INCH, 6), round(r.cut, 1), r.qty) for r in model.cut_list(P)] == [
        (18, 431.2, 26), (12, 278.8, 18), (7.023622, 152.4, 15), (4, 75.6, 6)]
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
        Params(bays=0)


@pytest.mark.parametrize(("kind", "count", "bores"), [("4-way tee", 4, [18.0] * 4), ("5-way", 5, [18.0] * 4 + [18.3])])
def test_stl_sockets(kind: str, count: int, bores: list[float]) -> None:
    """Socket count, bore and depth as measured from the STLs."""
    found = connectors.kind_sockets(kind)
    assert len(found) == count
    assert sorted(s.bore for s in found) == pytest.approx(bores, abs=0.05)
    assert all(25.9 <= s.depth <= 26.4 for s in found)


def unfitted_ends(turn: np.ndarray) -> list:
    """Conduit ends with no socket around them, after turning every placed author mesh by `turn` about its node."""
    needed, used = model.socket_directions(P), model.directions(P)
    radius = P.conduit_od / 2
    bad = []
    for node in model.nodes(P):
        kind = model.connector_kind(P, node)
        origin = np.array(P.position(node))
        mesh = connectors.load(connectors.FILES[kind]).copy()
        placed = connectors.placement(kind, needed[node], P.position(node))
        about = np.eye(4)
        about[:3, :3] = turn
        about[:3, 3] = origin - turn @ origin
        mesh.apply_transform(about @ placed)
        for d in used[node]:
            axis = np.array(d, dtype=float)
            side = np.roll(np.abs(axis), 1)
            inside = origin + axis * 20  # well within the socket
            seat = origin + axis * P.cube / 2
            solid = mesh.contains([seat - axis * 0.5, inside + side * (radius + 1.5), inside - side * (radius + 1.5)])
            empty = mesh.contains([seat + axis * 0.5, inside, inside + side * (radius - 0.5), inside - side * (radius - 0.5)])
            if not solid.all() or empty.any():
                bad.append((node, d))
    return bad


def test_conduit_seats_in_every_socket() -> None:
    """Every conduit end has a bore around it, walls beside it and its seat where the cut length expects."""
    assert unfitted_ends(np.eye(3)) == []


@pytest.mark.parametrize("turn", [np.diag([-1.0, -1.0, 1.0]), np.diag([1.0, -1.0, -1.0])], ids=["half-turn", "upside-down"])
def test_fit_check_catches_wrong_orientation(turn: np.ndarray) -> None:
    """Known-bad input: the check above must fail when connectors are turned."""
    assert unfitted_ends(turn)


def test_placements_are_never_mirrored() -> None:
    """Every placement is a proper rotation."""
    needed = model.socket_directions(P)
    for node in model.nodes(P):
        t = connectors.placement(model.connector_kind(P, node), needed[node], P.position(node))
        assert np.linalg.det(t[:3, :3]) == pytest.approx(1.0)


@pytest.mark.parametrize("bad", [{"depth": 77.0}, {"pitch": 50.0}, {"stub": 80.0}])
def test_unbuildable_spans_are_refused(bad: dict) -> None:
    """Connector arms would collide, or the stub could not seat in both parts."""
    with pytest.raises(ValueError):
        Params(**bad)


def test_diagram_source_covers_every_part() -> None:
    """One mesh per connector and one cylinder per pipe and cap."""
    text = scad(P, 1.0)
    assert text.count("import(") == len(model.nodes(P))
    assert text.count("cylinder(") == len(model.pipes(P)) + model.part_counts(P)["foot cap"]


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

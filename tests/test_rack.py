"""Model counts, STL measurements, and a fit check of the model against the author's meshes."""
from functools import cache
from typing import cast

import cadquery as cq
import numpy as np
import pytest
import trimesh

from rack import connectors, model
from rack.model import INCH, Params
from tools import make_insert_ref
from tools.make_cut_sheet import ROOT, readme_with_tables, sheet
from tools.make_diagrams import scad
from tools.make_foot_plug import RECESS, STOP_D, plug

P = Params()


@cache
def built(ribs: bool = True) -> cq.Workplane:
    """The plug, built once per variant: the threaded boolean is slow and memory hungry."""
    return plug(P, ribs=ribs)


def test_design_counts() -> None:
    """The numbers in the design brief, with the depth rails at a 6 inch cut and foot plugs in place of stubs."""
    assert model.part_counts(P) == {"3-way": 4, "4-way tee": 18, "5-way": 8, "foot plug": 6}
    assert [(round(r.span / INCH, 6), round(r.cut, 1), r.qty) for r in model.cut_list(P)] == [
        (18, 431.2, 26), (12, 278.8, 18), (7.023622, 152.4, 15)] 
    assert len(model.pack(P)) == 7
    assert P.level_z(P.shelves) / INCH == pytest.approx(55.7, abs=0.05)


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


@pytest.mark.parametrize(("kind", "count", "bores"), [("3-way", 3, [18.0] * 3), ("4-way tee", 4, [18.0] * 4), ("5-way", 5, [18.0] * 4 + [18.3])])
def test_stl_sockets(kind: str, count: int, bores: list[float]) -> None:
    """Socket count, bore and depth as measured from the STLs."""
    found = connectors.kind_sockets(kind)
    assert len(found) == count
    assert sorted(s.bore for s in found) == pytest.approx(bores, abs=0.05)
    assert all(25.9 <= s.depth <= 26.4 for s in found)


def unfitted_ends(turn: np.ndarray, p: Params = P) -> list:
    """Conduit ends with no socket around them, after turning every placed author mesh by `turn` about its node."""
    needed, used = model.socket_directions(p), model.directions(p)
    radius = p.conduit_od / 2
    bad = []
    for node in model.nodes(p):
        kind = model.connector_kind(p, node)
        origin = np.array(p.position(node))
        mesh = connectors.load(connectors.stl_file(kind)).copy()
        placed = connectors.placement(kind, needed[node], p.position(node))
        about = np.eye(4)
        about[:3, :3] = turn
        about[:3, 3] = origin - turn @ origin
        mesh.apply_transform(about @ placed)
        for d in used[node]:
            axis = np.array(d, dtype=float)
            side = np.roll(np.abs(axis), 1)
            inside = origin + axis * 20  # well within the socket
            seat = origin + axis * p.cube / 2
            solid = mesh.contains([seat - axis * 0.5, inside + side * (radius + 1.5), inside - side * (radius + 1.5)])
            empty = mesh.contains([seat + axis * 0.5, inside, inside + side * (radius - 0.5), inside - side * (radius - 0.5)])
            if not solid.all() or empty.any():
                bad.append((node, d))
    return bad


def test_conduit_seats_in_every_socket() -> None:
    """Every conduit end has a bore around it, walls beside it and its seat where the cut length expects."""
    assert unfitted_ends(np.eye(3)) == []


@pytest.mark.parametrize("design", [
    Params(levels=(model.Level(), model.Level(), model.Level("half"), model.Level("half"))),
    Params(bays=3, levels=(model.Level(), model.Level(bays=(True, False, True)))),
    Params(raised=False, levels=(model.Level(), model.Level("half"))),
], ids=["half", "gap", "unraised"])
def test_conduit_seats_in_other_designs(design: Params) -> None:
    assert unfitted_ends(np.eye(3), design) == []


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


@pytest.mark.parametrize("bad", [{"depth": 77.0}, {"pitch": 50.0}])
def test_unbuildable_spans_are_refused(bad: dict) -> None:
    """Connector arms would collide."""
    with pytest.raises(ValueError):
        Params(**bad)


def plug_points_inside(lift: float, ribs: bool) -> np.ndarray:
    """Plug surface points (about the plug axis) inside a bottom connector, with the plug `lift` mm above its design seat."""
    shape = cast(cq.Shape, built(ribs).val())
    points = np.array([v.toTuple() for v in shape.tessellate(0.02, 0.05)[0]])
    needed, found = model.socket_directions(P), []
    for node in model.nodes(P):
        if node[2]:
            continue
        kind = model.connector_kind(P, node)
        mesh = connectors.load(connectors.FILES[kind]).copy()
        mesh.apply_transform(connectors.placement(kind, needed[node], P.position(node)))
        x, y, _ = P.position(node)
        found.append(points[mesh.contains(points + [x, y, lift])])
    return np.vstack(found)


def test_plug_seats_in_every_bottom_socket() -> None:
    """In the author's meshes only the ribs interfere; raised 1 mm, the collar hits the socket mouth."""
    seat = -0.2  # the author's mouth faces sit 3.85 to 4.05 mm above the design seat plane
    assert len(plug_points_inside(seat, ribs=False)) == 0
    ribbed = plug_points_inside(seat, ribs=True)
    assert len(ribbed) > 0
    assert np.hypot(ribbed[:, 0], ribbed[:, 1]).min() > 8.8
    assert len(plug_points_inside(1.0, ribs=False)) > 0


def test_plug_is_a_single_solid() -> None:
    """It exports as one valid body."""
    part = built()
    assert part.solids().size() == 1
    assert cast(cq.Shape, part.val()).isValid()


@cache
def plug_mesh() -> trimesh.Trimesh:
    """Fine tessellation of the plug."""
    vertices, triangles = cast(cq.Shape, built().val()).tessellate(0.01, 0.1)
    return trimesh.Trimesh([v.toTuple() for v in vertices], triangles)


def insert_points_in_plug(turn: float) -> int:
    """Surface points of the insert, seated flush and turned `turn` degrees without moving along, inside the plug."""
    part = make_insert_ref.insert().rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180).translate(cq.Vector(0, 0, RECESS + make_insert_ref.LENGTH))
    outer = np.array([v.toTuple() for v in part.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), turn).tessellate(0.05, 0.2)[0]])
    outer = outer[np.hypot(outer[:, 0], outer[:, 1]) > 3.5]  # the outside of the insert, not its internal thread
    return int(plug_mesh().contains(outer).sum())


def test_insert_fits_recessed_in_the_cavity() -> None:
    """Seated the insert touches no plastic; turned without advancing, its thread would collide."""
    assert insert_points_in_plug(0) == 0
    assert insert_points_in_plug(60) > 0


def test_stud_passes_right_through() -> None:
    """A 1/4 inch rod on the axis, beyond the insert, meets no plastic."""
    rod = cq.Solid.makeCylinder(0.25 * INCH / 2, 20, cq.Vector(0, 0, RECESS + make_insert_ref.LENGTH))
    assert cast(cq.Shape, built().val()).intersect(rod).Volume() == pytest.approx(0, abs=1e-6)


def test_lip_stops_the_insert() -> None:
    """Just past the seated insert's narrow end there is plastic inside that end's own diameter."""
    assert STOP_D < make_insert_ref.CORE_NARROW_D
    radius = (STOP_D + make_insert_ref.CORE_NARROW_D) / 4
    shape = cast(cq.Solid, built().solids().val())
    above = RECESS + make_insert_ref.LENGTH + 0.5
    assert shape.isInside(cq.Vector(radius, 0, above), 1e-4)


def test_diagram_source_covers_every_part() -> None:
    """One mesh per connector and foot plug, one cylinder per pipe."""
    text = scad(P, 1.0)
    assert text.count("import(") == len(model.nodes(P)) + model.part_counts(P)["foot plug"]
    assert text.count("cylinder(") == len(model.pipes(P))


def test_no_socket_is_left_open() -> None:
    """The only socket without conduit is the downward one that takes a foot plug."""
    needed, used = model.socket_directions(P), model.directions(P)
    for node in model.nodes(P):
        assert needed[node] - used[node] <= ({(0, 0, -1)} if node[2] == 0 else set())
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

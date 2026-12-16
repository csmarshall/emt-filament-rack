"""The set screw holes cut where models/hole_picks.json says, and nowhere else."""
import numpy as np
import pytest

from tests.test_connectors import assert_m3_thread
from tools import make_connectors as mc
from tools import make_hole_picker as picker
from tools import screws
from tools.make_test_socket import M3_MAJOR_D


def assert_self_tap_bore(mesh, axis, out, bore_radius, wall):
    """A plain round hole of SELF_TAP_D right through the wall: open just inside it, plastic just outside, all round."""
    along = np.arange(bore_radius + 0.5, wall - 0.5, 0.05)
    first = np.eye(3)[int(np.argmin(abs(out)))]
    for angle in np.linspace(0, 2 * np.pi, 12, endpoint=False):
        radial = np.cos(angle) * first + np.sin(angle) * np.cross(out, first)
        line = axis + np.outer(along, out)
        assert not mesh.contains(line + radial * (mc.SELF_TAP_D / 2 - 0.05)).any(), (out, angle, "narrower than SELF_TAP_D")
        assert mesh.contains(line + radial * (mc.SELF_TAP_D / 2 + 0.05)).all(), (out, angle, "wider than SELF_TAP_D")


def test_only_holes_across_the_layers_print_sideways():
    """Parts print in their source frame, so a hole prints sideways exactly when it has no vertical component."""
    assert mc.prints_sideways(np.array([1.0, 0, 0])) and mc.prints_sideways(np.array([0, -1.0, 0]))
    assert not mc.prints_sideways(np.array([0, 0, 1.0]))
    assert mc.prints_sideways(np.array([1.0, 0, 1e-12]))  # float noise from a transform is still sideways


def spots(name):
    blank, openings = picker.blank(name)
    found = {screws.key(c): c for c in picker.candidates(blank, openings)}
    return blank, openings, found


@pytest.mark.parametrize("name", picker.PARTS)
def test_holes_are_cut_at_the_picks_and_nowhere_else(name):
    picks = set(screws.picks()[name])
    blank, openings, found = spots(name)
    assert picks and picks <= set(found)
    mesh = screws.build(name, labels=False)
    assert mesh.is_watertight and len(mesh.split()) == 1
    assert mesh.euler_number == blank.euler_number - 2 * len(picks)  # one tunnel per screw hole
    for spot_key, c in found.items():
        opening = openings[c["socket"]]
        axis, out, wall = screws.line(opening, c)
        middle = axis + out * (opening.bore / 2 + (wall - opening.bore / 2) / 2)
        if spot_key in picks and mc.prints_sideways(out):
            assert_self_tap_bore(mesh, axis, out, opening.bore / 2, wall)
        elif spot_key in picks:
            side = np.cross(np.array(opening.direction, float), out)
            assert_m3_thread(mesh, axis, out, side, opening.bore / 2, wall)
            along = np.arange(opening.bore / 2 + 0.5, wall - 0.5, 0.05)
            outside = axis + np.outer(along, out) + side * (M3_MAJOR_D / 2 + 0.05)
            assert mesh.contains(outside).all(), (name, spot_key, "wider than an M3 thread")
        else:
            assert mesh.contains([middle])[0], (name, spot_key)


@pytest.mark.parametrize("name", picker.PARTS)
def test_each_part_is_marked_m3_once(name):
    plain, marked = screws.build(name, labels=False), screws.build(name)
    assert 3 < plain.volume - marked.volume < 40  # one "M3", whatever the number of holes
    assert marked.is_watertight and len(marked.split()) == 1


@pytest.mark.parametrize("name", ["tee", "elbow", "sliding clamp"])
def test_the_mark_goes_on_the_flat_top_of_a_part_that_has_one(name):
    assert screws.marked(name).endswith(":0,0,1")


@pytest.mark.parametrize("name", picker.PARTS)
def test_the_marked_hole_is_one_of_the_picks(name):
    assert screws.marked(name) in screws.picks()[name]

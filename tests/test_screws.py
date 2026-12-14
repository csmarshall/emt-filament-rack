"""The set screw holes cut where models/hole_picks.json says, and nowhere else."""
import numpy as np
import pytest

from tests.test_connectors import assert_m3_thread
from tools import make_hole_picker as picker
from tools import screws


def spots(name):
    blank, openings = picker.blank(name)
    found = {screws.key(c): c for c in picker.candidates(blank, openings)}
    return blank, openings, found


@pytest.mark.parametrize("name", picker.PARTS)
def test_threads_are_cut_at_the_picks_and_nowhere_else(name):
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
        if spot_key in picks:
            side = np.cross(np.array(opening.direction, float), out)
            assert_m3_thread(mesh, axis, out, side, opening.bore / 2, wall, screws.scale(out))
        else:
            assert mesh.contains([middle])[0], (name, spot_key)


def test_only_top_face_holes_are_cut_wider():
    assert screws.scale(np.array([0.0, 0.0, 1.0])) == pytest.approx((3.2 + screws.TOP_EXTRA) / 3.2)
    for out in ([1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]):
        assert screws.scale(np.array(out)) == 1.0


@pytest.mark.parametrize("name", picker.PARTS)
def test_every_screw_hole_is_marked_m3(name):
    plain, marked = screws.build(name, labels=False), screws.build(name)
    holes = len(screws.picks()[name])
    assert holes * 3 < plain.volume - marked.volume < holes * 40
    assert marked.is_watertight and len(marked.split()) == 1

import numpy as np
import pytest

from rack import connectors
from tools import make_connectors as mc
from tools import make_hole_picker as picker


@pytest.mark.parametrize("name", picker.PARTS)
def test_every_author_hole_has_a_candidate_on_a_watertight_blank(name):
    blank, openings = picker.blank(name)
    assert blank.is_watertight and len(blank.split()) == 1
    spots = {(c["socket"], tuple(c["out"])) for c in picker.candidates(blank, openings)}
    source = connectors.load(picker.source_file(name))
    for index, opening in enumerate(openings):
        for axis, out in mc.set_screw_holes(source, opening):
            assert (index, tuple(int(v) for v in out)) in spots, (index, out)
            # the author's hole is filled on the blank: a ray up it now meets plastic
            assert blank.ray.intersects_any([axis + np.asarray(out) * (opening.bore / 2 + 0.05)], [out])[0]


@pytest.mark.parametrize("z", [6.0, 10.0, 14.0, 18.0, 22.0])
def test_five_way_braces_are_one_piece_with_their_webs(z):
    """The author's 5-way has a hairline slot between brace and web on three corners, so each slices as a loose sliver."""
    def outlines(mesh):
        return len(mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).discrete)

    assert outlines(connectors.load(connectors.FILES["5-way"])) > 1
    assert outlines(picker.blank("5-way")[0]) == 1


@pytest.mark.parametrize("corner", [(1, -1), (1, 1), (-1, 1), (-1, -1)])
def test_five_way_webs_are_flat_on_both_faces(corner):
    """Every corner web is one 4 mm plate: no step where the upper fin meets the lower rib."""
    mesh = picker.blank("5-way")[0]
    radial = np.array([*corner, 0]) / np.sqrt(2)
    side = np.array([-radial[1], radial[0], 0])
    centre = np.array([13.0, 13.0, 0.0])
    for z in (8.0, 14.0, 20.0):
        outer = 37.0 - (z - 4) * 0.44  # the web's sloping outer edge
        seam = 36.9 - (z - 4) * 0.83  # where the author's two halves meet
        for r in (outer - 1.0, seam + 0.3, seam, seam - 0.3, seam - 1.5):
            for sign in (1, -1):
                start = centre + radial * r + [0, 0, z] + side * sign * 3.5  # clear of the socket arms
                hit = mesh.ray.intersects_location([start], [-side * sign], multiple_hits=False)[0]
                assert 3.5 - np.linalg.norm(hit[0] - start) == pytest.approx(2.0, abs=0.02), (z, r, sign)

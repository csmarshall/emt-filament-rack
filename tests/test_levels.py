"""Half levels, per-level bays and the raised option."""
import pytest

from rack.model import INCH, Level, Params, connector_kind, cut_list, kind_for, nodes, part_counts, pipes

F, H = Level(), Level("half")


def test_defaults_are_todays_rack() -> None:
    assert part_counts(Params()) == {"3-way": 4, "4-way tee": 18, "5-way": 8, "foot plug": 6}


def test_two_half_levels() -> None:
    p = Params(levels=(F, F, H, H))
    assert part_counts(p) == {"3-way": 6, "4-way tee": 17, "5-way": 7, "sliding clamp": 3, "foot plug": 6}
    assert [(round(r.cut / INCH, 2), r.qty) for r in cut_list(p)] == [(16.98, 26), (10.98, 18), (6.0, 9), (2.49, 6)]


@pytest.mark.parametrize("bad", [
    {"levels": (H, F)}, {"levels": (Level(bays=(True, False)), F)}, {"levels": (F, Level(bays=(False, False)))},
    {"levels": (F, Level(bays=(True,)))}, {"levels": (F, H), "half_depth": 70.0}, {"levels": (F, H), "half_depth": 140.0},
    {"levels": (F, H), "half_depth": 110.0},  # the 78 mm clamp would hit the front connector
    {"bay_width": float("nan")}, {"depth": -1.0}, {"raised": False, "levels": ()}, {"raised": False, "levels": (H,)}])
def test_refused(bad: dict) -> None:
    with pytest.raises(ValueError):
        Params(**bad)


def test_gap_in_top_level() -> None:
    p = Params(bays=3, levels=(F, Level(bays=(True, False, True))))
    top = [n for n in nodes(p) if n[2] == 2]
    assert len(top) == 8 and {connector_kind(p, n) for n in top} == {"3-way"}


def test_wide_design() -> None:
    p = Params(bays=8, levels=(F,) * 10)
    assert part_counts(p)["foot plug"] == 18 and len(nodes(p)) == 9 * 2 * 11


def test_unraised() -> None:
    p = Params(raised=False)
    assert {n[2] for n in nodes(p)} == {0, 1, 2, 3}
    assert all(pipe.use != "leg" for pipe in pipes(p))
    assert p.level_z(0) == Params().level_z(0)


def test_kinds_follow_directions() -> None:
    x, nx, y, z, nz = (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)
    assert [kind_for(d) for d in ({x, nx, y, z, nz}, {x, y, z, nz}, {x, y, nz}, {y, z, nz}, {y, nz})] == [
        "5-way", "4-way tee", "3-way", "tee", "elbow"]


def test_half_levels_can_be_spaced_differently() -> None:
    same = Params(levels=(F, F, H, H))
    split = Params(levels=(F, F, H, H), half_pitch=8 * INCH + 26)
    step = 8 * INCH + 26 - same.pitch  # each half level sits this much lower
    assert [round(split.level_z(i) - same.level_z(i), 6) for i in range(5)] == [0, 0, 0, round(step, 6), round(2 * step, 6)]
    assert sorted(round(r.cut / INCH, 2) for r in cut_list(split) if "vertical" in r.uses) == [8.0, 10.98]
    assert part_counts(split) == part_counts(same)
    assert Params(levels=(F, F, H, H), half_pitch=None) == same  # combined is today's rack


@pytest.mark.parametrize("bad", [float("nan"), 10.0, 1e9])
def test_a_bad_half_spacing_is_refused(bad: float) -> None:
    with pytest.raises(ValueError):
        Params(levels=(F, H), half_pitch=bad)

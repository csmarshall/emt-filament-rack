"""The ballast shelf: cross members of two sliding clamps and a bar, a cinder block width apart, in every bottom bay."""
import json
from pathlib import Path

import pytest

from rack import model, web
from rack.model import INCH, Params

ROOT = Path(__file__).resolve().parent.parent
PARTS = (ROOT / "models" / "parts.json").read_text()
BLOCK = {"block_length": 15.625, "block_width": 7.625, "block_height": 7.625}
DEEP = 6.7  # a depth rail cut that leaves room for a 7.625" block (centre to centre 7.72")


def build(**changes: object) -> dict:
    state = web.DEFAULT_STATE | {"depth": DEEP, "half_depth": 3.0, "ballast": True} | changes
    return json.loads(web.build(json.dumps(state), PARTS))


def test_two_cross_members_per_bay() -> None:
    p = Params(bays=3, ballast=True, depth=DEEP * INCH + 26)
    assert model.part_counts(p)["sliding clamp"] == 12  # two bars of two clamps in each of three bays
    rail_count = sum(pipe.use == "depth rail" for pipe in model.pipes(p))
    (row,) = [r for r in model.cut_list(p) if "ballast bar" in r.uses]  # the bars are cut to the depth rails' length
    assert round(row.cut / INCH, 2) == DEEP and row.qty == rail_count + 6 and "depth rail" in row.uses
    assert len(model.ballast_bars(p)) == 6


def test_the_bars_are_a_block_width_apart_and_centred_in_the_bay() -> None:
    p = Params(bays=2, ballast=True, depth=DEEP * INCH + 26)
    xs = sorted(bar.x for bar in model.ballast_bars(p))
    assert xs[1] - xs[0] == pytest.approx(p.block_width)
    assert (xs[0] + xs[1]) / 2 == pytest.approx(p.bay_width / 2)
    assert xs[2] - xs[1] == pytest.approx(p.bay_width - p.block_width)  # the next bay's pair starts a bay along


def test_without_ballast_nothing_changes() -> None:
    assert model.part_counts(Params()) == {"3-way": 4, "4-way tee": 18, "5-way": 8, "foot plug": 6}
    assert model.ballast_bars(Params()) == ()


@pytest.mark.parametrize("bad", [
    {"raised": False},
    {"bay_width": 15.0 * INCH, "block_length": 12 * INCH, "block_width": 9 * INCH, "depth": 12 * INCH},  # bars hit the corner connectors
    {"block_width": 2.0 * INCH}])  # bars closer together than a clamp is long
def test_a_ballast_shelf_that_cannot_be_built_is_refused(bad: dict) -> None:
    base = {"ballast": True, "depth": DEEP * INCH + 26}
    with pytest.raises(ValueError):
        Params(**(base | bad))


@pytest.mark.parametrize(("misfit", "text"), [
    ({"bay_width": 16.0 * INCH}, "corner connectors"),  # a 15.625" block reaches the corner posts and connectors
    ({"block_height": 20.0 * INCH}, "taller"),  # taller than the opening under the first shelf
    ({"block_length": 8.0 * INCH}, "not under it")])  # barely longer than wide: the bars would sit at the block's edges
def test_a_block_that_does_not_fit_still_builds_the_shelf(misfit: dict, text: str) -> None:
    """The bars and clamps are built and the block drawn; only the block is flagged (#52)."""
    p = Params(**({"ballast": True, "depth": DEEP * INCH + 26} | misfit))
    assert len(model.ballast_bars(p)) == 2 * p.bays
    (reason,) = model.ballast_misfits(p)
    assert text in reason


def test_a_block_that_fits_has_no_misfits() -> None:
    assert model.ballast_misfits(Params(ballast=True, depth=DEEP * INCH + 26)) == []
    assert model.ballast_misfits(Params()) == []
    assert build()["ballast"]["misfits"] == [] and build(ballast=False)["ballast"] == {"blocks": [], "misfits": []}


def test_the_block_may_overhang_the_depth() -> None:
    """It rests across the two front-to-back bars and on the sliding clamps' flat tops, so the depth only sets the overhang."""
    reply = build(depth=6.0)  # 7.02" deep centre to centre against a 7.625" block: 0.3" over front and back, refused before
    assert "error" not in reply and len(reply["ballast"]["blocks"]) == 2
    assert "error" not in build(depth=3.0)  # a shallow rack: the block overhangs front and back
    assert len(model.ballast_bars(Params(ballast=True, depth=3.0 * INCH + 26))) == 4


@pytest.mark.parametrize(("depth", "rests_on"), [(6.0, "clamps"), (6.7, "clamps"), (12.0, "bars")])
def test_the_block_is_drawn_on_what_holds_it(depth: float, rests_on: str) -> None:
    """Over the clamps (when it reaches the front and back rails) it sits on their flat tops; otherwise on the bars."""
    p = Params(bays=1, ballast=True, depth=depth * INCH + 26)
    (block,) = web._blocks(p)
    bottom = block["centre"][2] - p.block_height / 2
    assert bottom == pytest.approx(p.level_z(0) + (p.cube / 2 if rests_on == "clamps" else p.conduit_od / 2))
    xs = sorted(bar.x for bar in model.ballast_bars(p))
    half = block["size"][0] / 2
    assert block["centre"][0] - half < xs[0] and xs[-1] < block["centre"][0] + half  # both bars under the block


@pytest.mark.parametrize(("changes", "text"), [
    ({"raised": False}, "raised off the ground"),
    ({"block_length": 12, "block_width": 9, "long": 13.0, "depth": 10.0}, "corner connectors")])
def test_the_page_says_why_a_ballast_is_refused(changes: dict, text: str) -> None:
    assert text in build(**changes)["error"]


@pytest.mark.parametrize(("changes", "text"), [
    ({"long": 13.0}, 'cinder block is 15.63" long'),
    ({"long": 15.0}, 'make long at least 15.63"'),  # the posts' connectors need the block clear of them
    ({"block_length": 8.0}, "under the block"),
    ({"block_height": 30.0}, "tall")])
def test_the_page_draws_a_block_that_does_not_fit_and_says_why(changes: dict, text: str) -> None:
    """The shelf is still built and drawn, the block with it, and the page says why the block will not go in (#52)."""
    reply = build(**changes)
    assert "error" not in reply
    assert any(text in reason for reason in reply["ballast"]["misfits"])
    assert len(reply["ballast"]["blocks"]) == 2 and sum(m["kind"] == "sliding clamp" for m in reply["meshes"]) == 8  # 2 bays x 2 bars x a clamp at each end


def test_the_ballast_is_drawn_and_counted() -> None:
    plain = build(ballast=False)
    with_ballast = build(bays=3, levels=[{"kind": "full", "bays": None}] * 2)
    assert len(with_ballast["ballast"]["blocks"]) == 3
    block = with_ballast["ballast"]["blocks"][0]
    assert block["size"] == pytest.approx([15.625 * INCH, 7.625 * INCH, 7.625 * INCH])
    clamps = [m for m in with_ballast["meshes"] if m["kind"] == "sliding clamp"]
    assert len(clamps) == 12 and plain["parts"].get("sliding clamp", 0) == 0
    assert with_ballast["footprint"]["length_mm"] > 0


def test_weight_counts_the_blocks_the_spool_load_and_the_total() -> None:
    reply = build(bays=3)
    weight = reply["weight"]
    spools = reply["capacity"]["full"] * 1.0 + reply["capacity"]["half"] * 0.5
    assert weight["ballast_kg"] == pytest.approx(3 * 12.7)
    assert weight["spools_kg"] == pytest.approx(spools)
    assert weight["loaded_kg"] == pytest.approx(weight["total_kg"] + spools + 3 * 12.7)
    assert weight["ballast_percent_of_spools"] == pytest.approx(3 * 12.7 / spools * 100, abs=0.5)
    assert build(bays=3, spool_kg=[2.0, 0.5])["weight"]["spools_kg"] == pytest.approx(spools + reply["capacity"]["full"])
    assert build(ballast=False)["weight"]["ballast_kg"] == 0


def test_the_ballast_settings_are_in_the_link() -> None:
    state = web.DEFAULT_STATE | {"ballast": True, "block_length": 14.0, "block_kg": 15.0, "spool_kg": [1.2, 0.6]}
    link = web.encode_state(json.dumps(state))
    assert "ballast=1" in link and json.loads(web.decode_state(link)) == state
    assert web.encode_state(json.dumps(web.DEFAULT_STATE)) == ""


def test_bad_block_numbers_are_refused() -> None:
    for bad in ({"block_kg": 0}, {"block_length": -1}, {"spool_kg": [1.0]}, {"block_kg": None}):
        assert "error" in build(**bad)


def test_a_half_level_and_ballast_together() -> None:
    reply = build(bays=3, levels=[{"kind": "full", "bays": None}] * 2 + [{"kind": "half", "bays": [False, True, False]}])
    assert "error" not in reply and reply["parts"]["sliding clamp"] == 12 + 2  # ballast clamps plus the half level's two

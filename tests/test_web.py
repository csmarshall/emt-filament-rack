"""The page's entry point, and the table it draws from."""
import json
import subprocess
import sys

import pytest

from rack import web
from rack.model import Level, Params, add_bay, nodes, spool_capacity, spool_fit, sticks_used
from tools import make_parts_table
from tools.make_cut_sheet import ROOT

CUBE_IN = 26 / 25.4
FULL = {"kind": "full", "bays": None}
PARTS = (ROOT / "models" / "parts.json").read_text() if (ROOT / "models" / "parts.json").exists() else "{}"


def request(**changes: object) -> str:
    base = {"long": 18 - CUBE_IN, "level_height": 12 - CUBE_IN, "depth": 6.0, "half_depth": (6 + CUBE_IN) / 2 - CUBE_IN,
            "bays": 2, "levels": [FULL] * 4, "raised": True, "spools": [200, 160]}
    return json.dumps(base | changes)


def test_default_reply_matches_cut_sheet() -> None:
    reply = json.loads(web.build(request(), PARTS))
    assert reply["sheet_md"] == (ROOT / "docs" / "CUT_SHEET.md").read_text()
    assert [(round(c["cut_in"], 2), c["qty"]) for c in reply["cuts"]] == [(16.98, 26), (10.98, 18), (6.0, 15)]


@pytest.mark.parametrize("bad", ["", "{}", "[]", request(long=None), request(long="abc"), request(bays=0), request(bays=2.5),
                                 request(bays=1000), request(levels=[FULL] * 500), request(depth=float("nan")),
                                 request(levels=[{"kind": "full", "bays": [False, False]}])])
def test_bad_input_is_an_error(bad: str) -> None:
    reply = json.loads(web.build(bad, PARTS))
    assert list(reply) == ["error"] and reply["error"]


def test_meshes_cover_nodes() -> None:
    levels = [FULL, FULL, {"kind": "half", "bays": [True, False, True]}]
    reply = json.loads(web.build(request(bays=3, levels=levels), PARTS))
    p = Params(bays=3, levels=(Level(), Level(), Level("half", (True, False, True))))
    assert len(reply["meshes"]) == len(nodes(p)) + reply["parts"]["foot plug"]
    assert any(m["kind"] == "sliding clamp" for m in reply["meshes"])


def test_spools() -> None:
    full, small = 6 * 25.4 + 26, (6 * 25.4 + 26) / 2
    assert spool_fit(160, full, 304.8) is None  # falls between the rails
    fit = spool_fit(200, full, 304.8)
    assert fit is not None and round(fit["above_rail_centres"], 1) == 62.6
    assert spool_fit(160, small, 304.8) is not None
    reply = json.loads(web.build(request(), PARTS))
    assert [(s["shelf"], s["diameter"], s["fit"] is None) for s in reply["spools"]] == [("full", 200, False)]  # no half shelves, no small spool
    halves = json.loads(web.build(request(levels=[FULL, FULL, {"kind": "half"}, {"kind": "half"}]), PARTS))["spools"]
    assert [(s["shelf"], s["diameter"]) for s in halves] == [("full", 200), ("full", 160), ("half", 200), ("half", 160)]


@pytest.mark.parametrize(("tall", "after"), [((2, 2, 1), (2, 2, 2, 1)), ((1, 2, 2), (1, 2, 2, 2)), ((2, 1), (2, 1, 1))])
def test_add_bay(tall: tuple[int, ...], after: tuple[int, ...]) -> None:
    levels = tuple(Level("half", tuple(t > i for t in tall)) for i in range(2))
    new = add_bay(levels, len(tall))
    assert tuple(sum((lv.bays or (True,) * len(after))[b] for lv in new) for b in range(len(after))) == after


def test_parts_json_is_current() -> None:
    assert json.loads((ROOT / "models" / "parts.json").read_text()) == json.loads(make_parts_table.table())


def test_stdlib_only() -> None:
    code = f"import sys; sys.path.insert(0, {str(ROOT)!r}); import rack.web"
    subprocess.run([sys.executable, "-I", "-S", "-c", code], check=True)


def test_sticks_used_and_capacity() -> None:
    p = Params()
    assert round(sticks_used(p), 2) == 6.07
    assert spool_capacity(p, 70.0) == {"full": 48, "half": 0}  # the raised bottom frame holds none
    assert spool_capacity(Params(raised=False), 70.0)["full"] == 48
    assert spool_capacity(Params(levels=(Level(), Level("half", (True, False)))), 55.0) == {"full": 14, "half": 7}
    reply = json.loads(web.build(request(), PARTS))
    assert round(reply["sticks_used"], 2) == 6.07 and reply["capacity"] == {"full": 48, "half": 0}
    assert "7 sticks of 10 ft to buy (6.07 used), assuming a tube cutter" in reply["sheet_md"]


def test_saw_kerf_is_counted() -> None:
    reply = json.loads(web.build(request(tube_cutter=False, kerf=0.125), PARTS))
    assert round(reply["sticks_used"], 2) == 6.14 and 'assuming 0.125" lost per cut' in reply["sheet_md"]
    assert "error" in json.loads(web.build(request(tube_cutter=False, kerf=-1), PARTS))
    assert "error" in json.loads(web.build(request(tube_cutter=False, kerf=None), PARTS))


def test_spools_are_placed_where_they_sit() -> None:
    placed = json.loads(web.build(request(), PARTS))["placed_spools"]
    assert len(placed) == 48 and {s["shelf"] for s in placed} == {"full"}
    assert min(s["centre"][2] for s in placed) > Params().level_z(1)  # nothing on the raised bottom frame
    levels = [FULL, {"kind": "half", "bays": [True, False]}]
    placed = json.loads(web.build(request(levels=levels), PARTS))["placed_spools"]
    assert sum(s["shelf"] == "half" for s in placed) == 7 and sum(s["shelf"] == "full" for s in placed) == 12
    p = Params(levels=(Level(), Level("half", (True, False))))
    assert all(p.depth - p.half < s["centre"][1] < p.depth for s in placed if s["shelf"] == "half")


def test_stock_length_is_an_input() -> None:
    reply = json.loads(web.build(request(stick=96), PARTS))
    assert len(reply["sticks"]) == 8 and round(reply["sticks_used"], 2) == 7.59 and reply["stick_in"] == 96
    assert "sticks of 8 ft to buy" in reply["sheet_md"]
    assert "error" in json.loads(web.build(request(stick=10), PARTS))  # shorter than a piece
    assert "error" in json.loads(web.build(request(stick=None), PARTS))


def test_spools_that_cannot_sit_there_are_not_counted() -> None:
    wide = json.loads(web.build(request(depth=10.0), PARTS))
    assert wide["capacity"] == {"full": 0, "half": 0} and wide["placed_spools"] == []


@pytest.mark.parametrize("bad", [{"spools": [0, 160]}, {"spools": [-200, 160]}, {"spool_widths": [0.025, 55]}])
def test_impossible_spools_are_refused(bad: dict) -> None:
    assert "error" in json.loads(web.build(request(**bad), PARTS))


@pytest.mark.parametrize(("changes", "message"), [
    ({"levels": [FULL, {"kind": "half"}], "half_depth": 5.0}, 'small (half depth rail) must be a cut of 2.05" to 2.93"'),
    ({"levels": [FULL, {"kind": "half"}], "depth": 8.0, "half_depth": 6.0}, 'small (half depth rail) must be a cut of 2.05" to 4.93"'),
    ({"long": 1.0}, 'long must be a cut of at least 2.05"'),
    ({"stick": 10}, 'long is longer than the stock length of 10.00"'),
    ({"long": 1.0, "unit": "cm"}, "long must be a cut of at least 5.2 cm")])
def test_errors_speak_in_cut_lengths(changes: dict, message: str) -> None:
    assert message in json.loads(web.build(request(**changes), PARTS))["error"]


def test_a_shelf_cannot_be_shorter_than_its_spool() -> None:
    reply = json.loads(web.build(request(level_height=7.8), PARTS))  # the 200 mm spool is 7.87"
    assert 'level post must be a cut of at least 7.87" to take the 7.87" spool on a full shelf' in reply["error"]
    assert "error" not in json.loads(web.build(request(level_height=7.9), PARTS))
    one = json.loads(web.build(request(level_height=4.0, levels=[FULL]), PARTS))  # nothing above the only shelf
    assert one["capacity"]["full"] == 12
    halves = [FULL, {"kind": "half"}, {"kind": "half"}]
    reply = json.loads(web.build(request(levels=halves, spools=[200, 300]), PARTS))
    assert "on a half shelf" in reply["error"]


def test_half_levels_take_their_own_post() -> None:
    halves = [FULL, {"kind": "half"}, {"kind": "half"}]
    reply = json.loads(web.build(request(levels=halves, half_level_height=8.0), PARTS))
    assert {round(c["cut_in"], 2) for c in reply["cuts"] if "vertical" in c["uses"]} == {8.0}  # the one full level above the bottom frame stands on the leg
    same = json.loads(web.build(request(levels=halves, half_level_height=None), PARTS))
    assert {round(c["cut_in"], 2) for c in same["cuts"] if "vertical" in c["uses"]} == {10.98}
    # the first half level stands on a full shelf, so the post under it must clear a full-size spool (7.87")
    low = json.loads(web.build(request(levels=halves, half_level_height=7.0), PARTS))
    assert 'level post (half) must be a cut of at least 7.87" to take the 7.87" spool on a full shelf' in low["error"]
    assert "error" in json.loads(web.build(request(levels=halves, half_level_height="x"), PARTS))
    # between half levels only the small spool has to fit (6.30")
    only_halves = [FULL, FULL, {"kind": "half"}, {"kind": "half"}]
    assert "error" not in json.loads(web.build(request(levels=only_halves, half_level_height=7.9), PARTS))


def test_the_spare_is_reported_as_a_length_and_a_percentage() -> None:
    reply = json.loads(web.build(request(), PARTS))
    spare = reply["spare"]
    stick = reply["stick_in"]
    assert spare["percent"] == round((len(reply["sticks"]) - reply["sticks_used"]) * 100)
    assert spare["text"].endswith(" in") and " ft " in spare["text"]
    assert json.loads(web.build(request(unit="cm"), PARTS))["spare"]["text"].endswith(" cm")
    assert stick == 120

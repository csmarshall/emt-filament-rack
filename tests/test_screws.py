"""The M3 set screws the rack needs."""
import json
import math
from pathlib import Path

from rack import model, web
from rack.model import Level, Params

PARTS = (Path(__file__).resolve().parent.parent / "models" / "parts.json").read_text()
F, H = Level(), Level("half")


def test_one_screw_per_conduit_end_and_none_for_foot_plugs() -> None:
    p = Params()
    screws = model.m3_screws(p)
    ends_by_socket = sum(len(d) for d in model.directions(p).values())  # counted from the sockets, not from the pipes
    assert screws["ends"] == ends_by_socket == 2 * len(model.pipes(p)) == 118
    assert (screws["clamps"], screws["count"]) == (0, 118)
    assert "plugs" not in screws


def test_each_sliding_clamp_takes_one_on_the_rail_through_it() -> None:
    plain = model.m3_screws(Params(levels=(F, F, F, F)))
    halves = model.m3_screws(Params(levels=(F, F, H, H)))
    assert halves["clamps"] == 3 and model.part_counts(Params(levels=(F, F, H, H)))["sliding clamp"] == 3
    assert halves["count"] > plain["count"] - 20  # fewer posts, plus the clamps' own screws


def test_ballast_bars_add_their_clamps_and_ends() -> None:
    base = model.m3_screws(Params())
    ballast = model.m3_screws(Params(ballast=True, depth=6.7 * 25.4 + 26))
    assert ballast["clamps"] == 4 * 2  # four clamps in each of two bays, one screw each on the rail
    assert ballast["ends"] == base["ends"] + 4 * 2  # each of the four bars has two ends in clamp sockets


def test_the_screw_is_long_enough_for_the_wall_plus_a_bite_and_is_a_standard_size() -> None:
    length = model.m3_screws(Params())["length_mm"]
    wall = (Params.cube - model.SOCKET_BORE) / 2
    assert length >= wall + model.SCREW_BITE and length in model.SCREW_LENGTHS
    assert length == 5  # the next standard size over 3.9 + 1.0 mm


def test_the_reply_gives_the_count_a_spare_allowance_and_the_length() -> None:
    state = web.DEFAULT_STATE
    reply = json.loads(web.build(json.dumps(state), PARTS))["screws"]
    assert reply["count"] == 118 and reply["length_mm"] == 5
    assert reply["buy"] == math.ceil(118 * 1.1)

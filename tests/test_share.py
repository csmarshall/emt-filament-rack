"""The shareable link: one canonical text per layout, and back."""
import json
import re
from pathlib import Path

import pytest

from rack import web

ROOT = Path(__file__).resolve().parent.parent

CUBE_IN = 26 / 25.4
DEFAULT = web.DEFAULT_STATE


def encode(**changes: object) -> str:
    return web.encode_state(json.dumps(DEFAULT | changes))


def decode(text: str) -> dict:
    return json.loads(web.decode_state(text))


HALF = [{"kind": "full", "bays": None}] * 2 + [{"kind": "half", "bays": [True, False, True]}]
LAYOUTS = [
    {"unit": "cm", "bays": 3, "levels": HALF},
    {"tube_cutter": False, "kerf": 0.125, "stick": 96, "raised": False},
    {"long": 20.5, "level_height": 11.25, "depth": 6.4, "spools": [210, 170], "spool_widths": [75, 50]},
    {"bays": 1, "levels": [{"kind": "full", "bays": None}, {"kind": "full", "bays": None}]},
    {"half_level_height": 7.5, "levels": HALF},
]


def test_the_default_rack_has_an_empty_link() -> None:
    assert encode() == ""
    assert decode("") == DEFAULT
    assert decode("#") == DEFAULT


@pytest.mark.parametrize("changes", LAYOUTS)
def test_a_layout_round_trips_and_the_link_is_stable(changes: dict) -> None:
    link = encode(**changes)
    assert link and "=" in link
    back = decode(link)
    assert back == DEFAULT | changes
    assert web.encode_state(json.dumps(back)) == link  # reading a link back gives the same link


def test_order_does_not_matter_but_the_link_is_canonical() -> None:
    link = encode(unit="cm", bays=3, levels=HALF)
    shuffled = "&".join(reversed(link.split("&")))
    assert decode(shuffled) == decode(link)
    assert web.encode_state(web.decode_state(shuffled)) == link


def test_switches_that_are_all_on_are_the_same_layout() -> None:
    explicit = [{"kind": "full", "bays": [True, True]}] * 4
    assert encode(levels=explicit) == ""


def test_the_default_lengths_decode_to_the_exact_defaults() -> None:
    assert decode("bays=2")["long"] == DEFAULT["long"]  # a rounded copy would split the cut list


@pytest.mark.parametrize("bad", ["long=abc", "nope=1", "bays", "bays=2&bays=3", "levels=Q", "levels=H12", "raised=maybe", "long=nan"])
def test_a_link_that_cannot_be_read_says_so(bad: str) -> None:
    reply = json.loads(web.decode_state(bad))
    assert list(reply) == ["error"] and reply["error"]


def test_every_input_on_the_page_is_in_the_link() -> None:
    """A new input added to the page without being carried in the link fails here."""
    page = (ROOT / "web" / "index.html").read_text()
    ids = set(re.findall(r'<(?:input|select)[^>]* id="([a-z_]+)"', page)) - {"share"}  # the link itself is not a setting
    carried = {"units": "unit", "long": "long", "level_height": "level_height", "depth": "depth", "half_depth": "half_depth",
               "half_level_height": "half_level_height", "emt_weight": "emt_kg_per_m", "ballast": "ballast", "block_length": "block_length", "block_width": "block_width", "block_height": "block_height", "block_kg": "block_kg", "kg_big": "spool_kg", "kg_little": "spool_kg", "fill": "fill_percent", "tube_cutter": "tube_cutter", "kerf": "kerf", "bays": "bays", "raised": "raised", "stick": "stick",
               "big": "spools", "little": "spools", "bigw": "spool_widths", "littlew": "spool_widths"}
    assert ids == set(carried), ids ^ set(carried)
    assert set(carried.values()) | {"levels"} == set(DEFAULT)


def test_a_decoded_link_builds_the_same_rack() -> None:
    parts = (ROOT / "models" / "parts.json").read_text()
    state = decode(encode(levels=HALF, bays=3, unit="cm"))
    assert json.loads(web.build(json.dumps(state), parts)) == json.loads(web.build(json.dumps(DEFAULT | {"levels": HALF, "bays": 3, "unit": "cm"}), parts))


def test_the_waste_note_follows_the_units() -> None:
    parts = (ROOT / "models" / "parts.json").read_text()
    state = DEFAULT | {"tube_cutter": False, "kerf": 0.25, "unit": "cm"}
    assert "assuming 0.635 cm lost per cut" in json.loads(web.build(json.dumps(state), parts))["waste_note"]
    assert 'assuming 0.25" lost per cut' in json.loads(web.build(json.dumps(state | {"unit": "in"}), parts))["waste_note"]


@pytest.mark.parametrize("bad", ["bays=1000000", "bays=13", "bays=0", "bays=2.5", "levels=" + ",".join(["F"] * 21), "levels=F" + "1" * 13,
                                 "spools=200", "spools=200,160,100", "spool_widths=70", "levels="])
def test_a_link_cannot_ask_for_more_than_the_builder_allows(bad: str) -> None:
    assert "error" in json.loads(web.decode_state(bad))


def test_a_rounded_copy_of_the_post_height_does_not_split_the_cut_list() -> None:
    parts = (ROOT / "models" / "parts.json").read_text()
    state = decode(encode(levels=[{"kind": "full", "bays": None}] * 2 + [{"kind": "half", "bays": None}] * 2, half_level_height=10.976378))
    posts = [c for c in json.loads(web.build(json.dumps(state), parts))["cuts"] if "vertical" in c["uses"]]
    assert len(posts) == 1  # 10.976378" is the default post to 6 places, not a second length

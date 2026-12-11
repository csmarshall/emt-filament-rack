"""Overall size and estimated weight."""
import json
from pathlib import Path

import pytest

from rack import model, web
from rack.model import Params

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = web.DEFAULT_STATE

PARTS = (ROOT / "models" / "parts.json").read_text()


def build(**changes: object) -> dict:
    return json.loads(web.build(json.dumps(DEFAULT | changes), PARTS))


def test_footprint_follows_the_spans() -> None:
    """Derived from the design numbers, not from the meshes the page measures."""
    p = Params()
    got = build()["footprint"]
    assert got["length_mm"] == pytest.approx(p.bays * p.bay_width + p.cube, abs=1)
    assert got["width_mm"] == pytest.approx(p.depth + p.cube, abs=1)
    assert got["height_mm"] == pytest.approx(p.level_z(len(p.frames) - 1) + p.cube / 2, abs=1)


def test_a_half_level_does_not_widen_the_rack() -> None:
    plain = build()["footprint"]
    half = build(levels=[{"kind": "full", "bays": None}] * 2 + [{"kind": "half", "bays": None}])["footprint"]
    assert half["width_mm"] == pytest.approx(plain["width_mm"], abs=1)
    assert half["length_mm"] == pytest.approx(plain["length_mm"], abs=1)


def test_conduit_weight_is_length_times_weight_per_metre() -> None:
    p = Params()
    metres = sum(r.cut * r.qty for r in model.cut_list(p)) / 1000
    weight = build()["weight"]
    assert weight["conduit_kg"] == pytest.approx(metres * 0.43, abs=0.01)
    assert weight["total_kg"] == pytest.approx(weight["conduit_kg"] + weight["printed_kg"], abs=0.01)
    assert build(emt_kg_per_m=0.86)["weight"]["conduit_kg"] == pytest.approx(2 * weight["conduit_kg"], abs=0.01)


def test_printed_weight_scales_with_how_solid_the_prints_are() -> None:
    full, half = build(fill_percent=100)["weight"]["printed_kg"], build(fill_percent=50)["weight"]["printed_kg"]
    assert half == pytest.approx(full / 2, rel=1e-6)
    assert 0.5 < build()["weight"]["printed_kg"] < 15  # 30 connectors and 6 plugs: a few kg, not grams or tonnes


@pytest.mark.parametrize("bad", [{"emt_kg_per_m": 0}, {"emt_kg_per_m": -1}, {"fill_percent": 0}, {"fill_percent": 101}, {"fill_percent": None}])
def test_impossible_weights_are_refused(bad: dict) -> None:
    assert "error" in build(**bad)


def test_every_part_has_a_volume_and_bounds() -> None:
    for kind, part in json.loads(PARTS).items():
        low, high = part["bounds"]
        assert part["volume_cm3"] > 1, kind
        assert all(h > lo for lo, h in zip(low, high, strict=True)), kind

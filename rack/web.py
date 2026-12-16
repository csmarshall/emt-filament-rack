"""The page's entry point: JSON in, JSON out. Standard library only."""
import json
import logging
import math
from urllib.parse import parse_qsl

from rack import model, place, report
from rack.model import INCH, Level, Params

log = logging.getLogger(__name__)

MAX_BAYS, MAX_LEVELS = 12, 20  # beyond this the page would stall, and no such rack is sensible
MIN_SPOOL_WIDTH = 10.0  # mm; narrower is a typing mistake, and thousands of them would stall the page
NAMES = {"long": "long", "level_height": "level post", "half_level_height": "level post (half)", "depth": "medium (depth rail)", "half_depth": "small (half depth rail)"}


def _number(request: dict, name: str) -> float:
    value = request[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    return float(value)


def _levels(items: list) -> tuple[Level, ...]:
    if len(items) > MAX_LEVELS:
        raise ValueError(f"at most {MAX_LEVELS} levels")
    return tuple(Level(item["kind"], None if item.get("bays") is None else tuple(bool(b) for b in item["bays"])) for item in items)


def _check_lengths(request: dict, stick: float, halves: bool) -> None:
    """Refuse impossible lengths in the words and units of the page, before `Params` would in its own."""
    def say(mm: float) -> str:
        return f"{mm / 10:.1f} cm" if request.get("unit") == "cm" else f'{mm / INCH:.2f}"'

    cube = Params.cube
    arm = cube / 2 + Params.socket_depth
    shortest = 2 * arm - cube  # closer than this and two connectors collide
    cuts = {name: _number(request, name) * INCH for name in NAMES
            if (name != "half_depth" or halves) and (name != "half_level_height" or request.get(name) is not None)}
    for name, cut in cuts.items():
        if cut > stick:
            raise ValueError(f"{NAMES[name]} is longer than the stock length of {say(stick)}")
        if name not in ("half_depth", "half_level_height") and not cut >= shortest - 1e-6:
            raise ValueError(f"{NAMES[name]} must be a cut of at least {say(shortest)}")
    if halves:  # the sliding clamp reaches as far along its rail as a connector arm, both ways
        longest = cuts["depth"] - 2 * arm
        if longest < shortest - 1e-6:
            raise ValueError(f"{NAMES['depth']} must be a cut of at least {say(shortest + 2 * arm)} to carry half levels")
        if not shortest - 1e-6 <= cuts["half_depth"] <= longest + 1e-6:
            raise ValueError(f"{NAMES['half_depth']} must be a cut of {say(shortest)} to {say(longest)}")


def _say(request: dict, mm: float) -> str:
    return f"{mm / 10:.1f} cm" if request.get("unit") == "cm" else f'{mm / INCH + 1e-9:.2f}"'  # 7.625" reads 7.63", not 7.62"


def _block(request: dict) -> tuple[float, float, float]:
    """The cinder block's length, width and height, in mm."""
    length, width, height = (_positive(request, k, 1) * INCH for k in ("block_length", "block_width", "block_height"))
    return length, width, height


def _check_ballast(request: dict, span) -> None:
    """Refuse a ballast shelf the rack cannot build, in the page's words and units.

    A block that does not fit is not refused here: the shelf is still built and the block drawn as a misfit (#52).
    """
    if not request.get("ballast"):
        return
    cube = Params.cube
    arm = cube / 2 + Params.socket_depth
    _, width, _ = _block(request)
    bay = span("long")  # no depth check: the block may overhang front and back (#48)
    if not request.get("raised", True):
        raise ValueError("The ballast shelf needs 'raised off the ground' ticked: unraised, the bottom frame is a spool shelf")
    if width < 2 * arm:
        raise ValueError(f"The two cross members would be closer together than a sliding clamp is long: the block width must be at least {_say(request, 2 * arm)}")
    if bay - width < 4 * arm:
        raise ValueError(f"The cross members would hit the corner connectors: make long at least {_say(request, width + 4 * arm - cube)}")


def _ballast_misfits(request: dict, p: Params) -> list[str]:
    """Why the cinder block will not go on the ballast shelf, in the page's words and units; empty when it fits."""
    if not p.ballast:
        return []
    length, width, height = _block(request)
    bay, leg = p.bay_width, p.cut(p.leg)
    out: list[str] = []
    if length > bay - p.cube:  # the block lies across the bay and must clear the posts' corner connectors
        out.append(f"The cinder block is {_say(request, length)} long but only {_say(request, bay - p.cube)} fits between the corner connectors: make long at least {_say(request, length)}")
    if length < width + p.conduit_od:
        out.append(f"The cinder block must be longer than it is wide (by {_say(request, p.conduit_od)}): the cross members sit a block width apart, under the block")
    if height > leg:
        out.append(f"The cinder block is {_say(request, height)} tall but the opening under the first shelf is {_say(request, leg)}: make long at least {_say(request, height)}")
    return out


def params(request: dict) -> Params:
    """Design inputs from the page's request, whose lengths are cut lengths in inches."""
    cube = Params.cube

    def span(name: str) -> float:
        return round(_number(request, name) * INCH + cube, 3)  # to 0.001 mm, so equal pieces group together

    bays = _number(request, "bays")
    if not (bays.is_integer() and 1 <= bays <= MAX_BAYS):
        raise ValueError(f"bays must be a whole number from 1 to {MAX_BAYS}")
    levels = _levels(request["levels"])
    half = span("half_depth") if any(level.kind == "half" for level in levels) else None
    kerf = 0.0 if request.get("tube_cutter", True) else _number(request, "kerf") * INCH
    stick = _number(request, "stick") * INCH if "stick" in request else Params.stick
    _check_lengths(request, stick, half is not None)
    _check_ballast(request, span)
    half_pitch = None if request.get("half_level_height") is None else span("half_level_height")
    return Params(kerf=kerf, bays=int(bays), levels=levels, stick=stick, half_pitch=half_pitch, bay_width=span("long"), leg=span("long"), pitch=span("level_height"),
                  depth=span("depth"), half_depth=half, raised=bool(request["raised"]), ballast=bool(request.get("ballast")),
                  **({k: _positive(request, k, 1) * INCH for k in ("block_length", "block_width", "block_height")} if request.get("ballast") else {}))


def _meshes(p: Params, parts: dict) -> list[dict]:
    needed = model.socket_directions(p)
    out = []
    for node in model.nodes(p):
        kind = model.connector_kind(p, node)
        axis = (0, 1, 0) if kind == model.CLAMP else None  # the clamp slides along a depth rail
        out.append({"kind": kind, "matrix": place.matrix(parts[kind], needed[node], p.position(node), axis)})
        if node[2] == 0 and node[1] != 2:
            x, y, _ = p.position(node)
            out.append({"kind": "foot plug", "matrix": [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, 0], [0, 0, 0, 1]]})
    for bar in model.ballast_bars(p):  # a sliding clamp on the front width rail and one on the back, sockets facing each other
        for y, facing in ((bar.y0, (0, 1, 0)), (bar.y1, (0, -1, 0))):
            out.append({"kind": model.CLAMP, "matrix": place.matrix(parts[model.CLAMP], {facing}, (bar.x, y, bar.z), (1, 0, 0))})
    return out


def _pipes(p: Params) -> list[dict]:
    """The cut piece of each pipe, ending at the socket floors."""
    out = []
    for pipe in model.pipes(p):
        a, b = p.position(pipe.start), p.position(pipe.end)
        length = sum((y - x) ** 2 for x, y in zip(a, b, strict=True)) ** 0.5
        step = [(y - x) / length * p.cube / 2 for x, y in zip(a, b, strict=True)]
        out.append({"from": [x + s for x, s in zip(a, step, strict=True)], "to": [y - s for y, s in zip(b, step, strict=True)]})
    for bar in model.ballast_bars(p):  # from socket floor to socket floor
        out.append({"from": [bar.x, bar.y0 + p.cube / 2, bar.z], "to": [bar.x, bar.y1 - p.cube / 2, bar.z]})
    return out


def _blocks(p: Params) -> list[dict]:
    """The cinder blocks resting across each bay's two bars, in mm, drawn even when they do not fit (#52).

    A block that reaches the front and back rails rests on the sliding clamps' flat tops there, a little above the bars.
    """
    if not p.ballast:
        return []
    over_clamps = p.block_width / 2 >= p.depth / 2 - p.cube / 2
    top = p.level_z(0) + (p.cube / 2 if over_clamps else p.conduit_od / 2)
    return [{"centre": [bay * p.bay_width + p.bay_width / 2, p.depth / 2, top + p.block_height / 2],
             "size": [p.block_length, p.block_width, p.block_height]} for bay in range(p.bays)]


def _spools(p: Params, diameters: list) -> list[dict]:
    """The side views: every spool size on every kind of shelf, the small size only when there are half shelves."""
    shelves = [("full", p.depth, p.pitch)]
    if any(level.kind == "half" for level in p.levels):
        shelves.append(("half", p.half, p.half_post))
    else:
        diameters = diameters[:1]
    return [{"shelf": name, "diameter": d, "rail_spacing": depth, "pitch": pitch, "fit": model.spool_fit(float(d), depth, pitch)}
            for name, depth, pitch in shelves for d in diameters]


def _check_headroom(p: Params, diameters: list, unit: str) -> None:
    """A shelf with another above it needs an opening at least its spool's diameter, or the spool cannot go in."""
    def say(mm: float) -> str:
        return f"{mm / 10:.1f} cm" if unit == "cm" else f'{mm / INCH:.2f}"'

    for level in range(1 if p.raised else 0, len(p.frames) - 1):
        half = p.frames[level].kind == "half"
        diameter = float(diameters[half])
        above = p.frames[level + 1].kind == "half"  # the post up to the next level is that level's
        opening = p.cut(p.rise(level + 1))  # the post as cut: clear height between the connectors
        if opening < diameter - 1e-6:
            name = "level post" + (f" ({'half' if above else 'full'})" if p.half_pitch is not None else "")
            raise ValueError(f"{name} must be a cut of at least {say(diameter)} to take the {say(diameter)} spool "
                             f"on a {'half' if half else 'full'} shelf")


def _placed(p: Params, diameters: list, widths: list) -> list[dict]:
    """Every spool that can sit on a shelf: across its two rails, side by side between the connectors, clear of the shelf above.

    `diameters` and `widths` are (large for full shelves, small for half shelves), in mm.
    """
    large, small = (float(d) for d in diameters)
    wide, narrow = (float(w) for w in widths)
    if not (large > 0 and small > 0):
        raise ValueError("spool diameters must be above zero")
    if not (wide >= MIN_SPOOL_WIDTH and narrow >= MIN_SPOOL_WIDTH):
        raise ValueError(f"spool widths must be at least {MIN_SPOOL_WIDTH:g} mm")
    out = []
    for level in range(1 if p.raised else 0, len(p.frames)):  # the raised bottom frame holds none
        half = p.frames[level].kind == "half"
        diameter, width = (small, narrow) if half else (large, wide)
        apart = p.half if half else p.depth
        fit = model.spool_fit(diameter, apart, p.rise(level + 1) if level + 1 < len(p.frames) else p.pitch)
        if fit is None:
            continue
        for bay, on in enumerate(p.bays_on(level)):
            for i in range(int(p.cut(p.bay_width) // width) if on else 0):
                x = bay * p.bay_width + p.cube / 2 + (i + 0.5) * width
                out.append({"shelf": "half" if half else "full", "diameter": diameter, "width": width,
                            "centre": [x, p.depth - apart / 2, p.level_z(level) + fit["above_rail_centres"]]})
    return out


_CUBE_IN = Params.cube / INCH
# What a fresh page shows; a link leaves out anything equal to this. Lengths are cut lengths in inches, spools in mm.
DEFAULT_STATE: dict = {
    "unit": "in", "long": 18 - _CUBE_IN, "level_height": 12 - _CUBE_IN, "depth": 6.0, "half_depth": (6 + _CUBE_IN) / 2 - _CUBE_IN,
    "half_level_height": None, "emt_kg_per_m": 0.43, "fill_percent": 80.0, "ballast": False, "block_length": 15.625,
    "block_width": 7.625, "block_height": 7.625, "block_kg": 12.7, "spool_kg": [1.0, 0.5], "bays": 2, "raised": True, "tube_cutter": True, "kerf": 0.125, "stick": 120.0, "spools": [200.0, 160.0],
    "spool_widths": [70.0, 55.0], "levels": [{"kind": "full", "bays": None}] * 4,
}
_ORDER = list(DEFAULT_STATE)


def _text(value: object) -> str:
    """One canonical text per value, so the same layout always gives the same link."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return f"{float(value):.6f}".rstrip("0").rstrip(".") or "0"
    if isinstance(value, list) and value and isinstance(value[0], dict):  # levels
        return ",".join(level["kind"][0].upper() + ("" if level["bays"] is None or all(level["bays"])
                                                     else "".join("1" if on else "0" for on in level["bays"]))
                        for level in value)
    if isinstance(value, list):
        return ",".join(_text(v) for v in value)
    return str(value)


def encode_state(state: str) -> str:
    """The link text (without #) for a page state; empty for the default rack."""
    data = DEFAULT_STATE | json.loads(state)
    return "&".join(f"{key}={_text(data[key])}" for key in _ORDER if _text(data[key]) != _text(DEFAULT_STATE[key]))


def _read(key: str, text: str) -> object:
    default = DEFAULT_STATE[key]
    if default is None:  # an optional length
        value = float(text)
        if not math.isfinite(value):
            raise ValueError(f"{key} must be a number")
        return value
    if key == "unit":
        if text not in ("in", "cm"):
            raise ValueError("unit must be in or cm")
        return text
    if isinstance(default, bool):
        if text not in ("0", "1"):
            raise ValueError(f"{key} must be 0 or 1")
        return text == "1"
    if isinstance(default, (int, float)):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError(f"{key} must be a number")
        if key == "bays":
            if not (value.is_integer() and 1 <= value <= MAX_BAYS):
                raise ValueError(f"bays must be a whole number from 1 to {MAX_BAYS}")
            return int(value)
        return value
    if key == "levels":
        out = []
        items = text.split(",")
        if len(items) > MAX_LEVELS:
            raise ValueError(f"at most {MAX_LEVELS} levels")
        for item in items:
            if not item or item[0] not in "FH" or set(item[1:]) - {"0", "1"}:
                raise ValueError(f"levels: {item!r} is not F or H with optional bay switches")
            if len(item) - 1 > MAX_BAYS:
                raise ValueError(f"at most {MAX_BAYS} bay switches per level")
            out.append({"kind": "full" if item[0] == "F" else "half", "bays": [c == "1" for c in item[1:]] or None})
        return out
    values = [float(v) for v in text.split(",")]
    if len(values) != len(default):
        raise ValueError(f"{key} needs {len(default)} values")
    return values


def decode_state(link: str) -> str:
    """The page state for a link (with or without #), or {"error": message}."""
    try:
        state = dict(DEFAULT_STATE)
        seen = set()
        for key, text in parse_qsl(link.lstrip("#"), keep_blank_values=True, strict_parsing=bool(link.lstrip("#"))):
            if key not in DEFAULT_STATE:
                raise ValueError(f"unknown setting {key!r}")
            if key in seen:
                raise ValueError(f"{key} appears twice")
            seen.add(key)
            state[key] = _read(key, text)
        return json.dumps(state)
    except (ValueError, TypeError) as e:
        return json.dumps({"error": f"This link could not be read ({e}), so the default rack is shown."})


ASA_G_PER_CM3 = 1.07  # printed density; stated on the page


def _positive(request: dict, name: str, default: float, top: float | None = None) -> float:
    value = _number(request, name) if name in request else default
    if not (value > 0 and (top is None or value <= top)):
        raise ValueError(f"{name} must be above zero" + (f" and at most {top:g}" if top else ""))
    return value


def _footprint(meshes: list[dict], parts: dict) -> dict:
    """The box around every part as placed, in mm: length (left to right), width (front to back) and height."""
    low, high = [math.inf] * 3, [-math.inf] * 3
    for mesh in meshes:
        (x0, y0, z0), (x1, y1, z1) = parts[mesh["kind"]]["bounds"]
        for corner in ((x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)):
            for axis in range(3):
                v = sum(mesh["matrix"][axis][k] * corner[k] for k in range(3)) + mesh["matrix"][axis][3]
                low[axis], high[axis] = min(low[axis], v), max(high[axis], v)
    return {"length_mm": high[0] - low[0], "width_mm": high[1] - low[1], "height_mm": high[2] - low[2]}


def _weight(p: Params, counts: dict, parts: dict, request: dict, placed: list[dict]) -> dict:
    """An empty rack (conduit by length, printed parts by volume), the spools it could hold, and the ballast."""
    per_metre = _positive(request, "emt_kg_per_m", 0.43)
    solid = _positive(request, "fill_percent", 80.0, 100) / 100
    conduit = sum(row.cut * row.qty for row in model.cut_list(p)) / 1000 * per_metre
    printed = sum(parts[kind]["volume_cm3"] * qty for kind, qty in counts.items()) * ASA_G_PER_CM3 * solid / 1000
    kg = request.get("spool_kg", [1.0, 0.5])
    if not (isinstance(kg, list) and len(kg) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 for v in kg)):
        raise ValueError("spool_kg needs two weights, in kg, for a full-shelf and a half-shelf spool")
    spools = sum(kg[spool["shelf"] == "half"] for spool in placed)  # the most the open shelves can hold
    ballast = len(_blocks(p)) * _positive(request, "block_kg", 12.7) if p.ballast else 0.0
    return {"conduit_kg": conduit, "printed_kg": printed, "total_kg": conduit + printed, "spools_kg": spools, "ballast_kg": ballast,
            "loaded_kg": conduit + printed + spools + ballast,
            "ballast_percent_of_spools": ballast / spools * 100 if spools else 0.0}


def _screws(p: Params) -> dict:
    """The M3 set screw count, its standard length and how many to buy with ten percent spare."""
    screws = model.m3_screws(p)
    return screws | {"buy": math.ceil(screws["count"] * 1.1)}


def build(request: str, parts: str) -> str:
    """Everything the page shows for one request, or {"error": message}."""
    try:
        data = json.loads(request)
        p = params(data)
        _check_headroom(p, data.get("spools", [200, 160]), data.get("unit", "in"))
        table = json.loads(parts)
        meshes = _meshes(p, table)
        spare = (len(model.pack(p)) - model.sticks_used(p)) * p.stick  # mm of stock bought and not used
        placed = _placed(p, data.get("spools", [200, 160]), data.get("spool_widths", [70, 55]))
        reply = {
            "parts": model.part_counts(p),
            "cuts": [{"cut_in": r.cut / INCH, "cut_mm": r.cut, "qty": r.qty, "uses": list(r.uses)} for r in model.cut_list(p)],
            "sticks": [[length / INCH for length in stick] for stick in model.pack(p)],
            "sheet_md": report.sheet(p),
            "waste_note": report.waste_note(p, data.get("unit", "in")),
            "sticks_used": model.sticks_used(p),
            "stick_in": round(p.stick / INCH, 3),
            "spare": {"text": report.spare_text(spare, data.get("unit", "in")), "percent": report.spare_percent(spare, p.stick)},
            "capacity": {shelf: sum(s["shelf"] == shelf for s in placed) for shelf in ("full", "half")},
            "meshes": meshes,
            "footprint": _footprint(meshes, table),
            "weight": _weight(p, model.part_counts(p), table, data, placed),
            "ballast": {"blocks": _blocks(p), "misfits": _ballast_misfits(data, p)},
            "screws": _screws(p),
            "pipes": _pipes(p),
            "spools": _spools(p, data.get("spools", [200, 160])),
            "placed_spools": placed,
        }
    except KeyError as e:
        return json.dumps({"error": f"missing input {e}"})
    except (ValueError, TypeError, AttributeError) as e:
        log.info("refused request: %s", e)
        return json.dumps({"error": str(e)})
    return json.dumps(reply)


def add_bay(request: str) -> str:
    """The levels after adding one bay: {"bays", "levels"} in, the same out."""
    data = json.loads(request)
    levels = model.add_bay(_levels(data["levels"]), int(data["bays"]))
    return json.dumps({"bays": int(data["bays"]) + 1,
                       "levels": [{"kind": lv.kind, "bays": None if lv.bays is None else list(lv.bays)} for lv in levels]})

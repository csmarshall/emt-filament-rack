"""The rack as data: nodes (connectors) and the conduit pieces between them.

Every count, cut length and diagram is derived from this model. Axes: x is width, y is depth (front to back), z is up. Units are mm.
"""
import logging
import math
from collections import Counter
from dataclasses import dataclass
from functools import cache
from typing import Literal

log = logging.getLogger(__name__)

INCH = 25.4
Node = tuple[int, int, int]  # (post column, row: 0 front / 1 back / 2 clamp on a depth rail, level: 0 = bottom frame)
Direction = tuple[int, int, int]
CLAMP = "sliding clamp"


@dataclass(frozen=True)
class Level:
    """One shelf level. A half level is half the depth, against the back. `bays` of None means every bay."""

    kind: Literal["full", "half"] = "full"
    bays: tuple[bool, ...] | None = None


@dataclass(frozen=True)
class Params:
    """Design inputs. Spans are centre-to-centre."""

    bays: int = 2
    levels: tuple[Level, ...] = (Level(),) * 4  # above the bottom frame; not raised: the first one is the bottom frame
    bay_width: float = 18 * INCH
    depth: float = 6 * INCH + 26.0  # 6" cut: seats a spool at about the height the printed-bracket rack did
    leg: float = 18 * INCH  # bottom frame to shelf 1
    pitch: float = 12 * INCH  # shelf to shelf
    conduit_od: float = 17.93
    cube: float = 26.0  # connector centre block; conduit seats against its faces
    socket_depth: float = 26.0
    plug_collar: float = 4.0  # foot plug collar below the bottom socket mouth
    stick: float = 120 * INCH
    kerf: float = 0.0  # conduit lost per cut: nothing with a tube cutter, about the blade width with a saw
    half_depth: float | None = None  # None: half of depth
    half_pitch: float | None = None  # spacing of half levels; None: the same as `pitch`
    raised: bool = True
    ballast: bool = False  # cross members on the bottom frame, a cinder block width apart, in every bay
    block_length: float = 15.625 * INCH  # a nominal 8 x 8 x 16 cinder block, as built
    block_width: float = 7.625 * INCH
    block_height: float = 7.625 * INCH

    def __post_init__(self) -> None:
        for name in ("bay_width", "depth", "leg", "pitch", "stick", "half_pitch"):
            if getattr(self, name) is not None and not math.isfinite(getattr(self, name)):
                raise ValueError(f"{name} must be a number")
        if not 0 <= self.kerf <= INCH:
            raise ValueError("kerf must be from 0 to 1 inch")
        if self.bays < 1 or not self.levels:
            raise ValueError("bays and levels must be at least 1")
        arm = self.cube / 2 + self.socket_depth
        minimum = dict.fromkeys(("bay_width", "depth", "leg", "pitch"), 2 * arm)  # closer, and two connectors collide
        if self.half_pitch is not None:
            minimum["half_pitch"] = 2 * arm
        for name, low in minimum.items():
            if not low <= getattr(self, name) <= self.stick + self.cube:
                raise ValueError(f"{name} must be at least {low:g} mm and cut from one stick")
        self._check_levels(arm)
        if self.ballast:
            self._check_ballast(arm)

    def _check_levels(self, arm: float) -> None:
        kinds = [level.kind for level in self.frames]
        if kinds[0] != "full":
            raise ValueError("the bottom level must be a full level")
        if kinds != sorted(kinds):  # "full" sorts before "half"
            raise ValueError("full levels must all be below the half levels")
        for index, level in enumerate(self.levels):
            if level.kind not in ("full", "half"):
                raise ValueError(f"level kind {level.kind!r} is not full or half")
            if level.bays is None:
                continue
            if len(level.bays) != self.bays or not any(level.bays):
                raise ValueError(f"each level needs {self.bays} bay switches with at least one on")
            if level.kind == "full" and index < len(self.levels) - 1 and not all(level.bays):
                raise ValueError("only half levels and the top level can have bays switched off")
        # the sliding clamp reaches as far along its rail as a connector arm, both ways
        if "half" in kinds and not 2 * arm <= self.half <= self.depth - 2 * arm:
            raise ValueError(f"half_depth must be {2 * arm:g} to {self.depth - 2 * arm:g} mm")

    def _check_ballast(self, arm: float) -> None:
        if not self.raised:
            raise ValueError("a ballast shelf needs the raised bottom frame: unraised, that frame is a spool shelf")
        if not all(math.isfinite(v) and v > 0 for v in (self.block_length, self.block_width, self.block_height)):
            raise ValueError("the cinder block sizes must be above zero")
        # A block that does not fit is not refused: the shelf is still built and the block drawn as a misfit (#52)
        if self.block_width < 2 * arm:
            raise ValueError("the two cross members would be closer together than a sliding clamp is long")
        if self.bay_width - self.block_width < 4 * arm:  # each bar's clamp (arm long) must clear the corner connector (arm long)
            raise ValueError("the cross members would hit the corner connectors")

    @property
    def half(self) -> float:
        """Depth of a half level."""
        return self.depth / 2 if self.half_depth is None else self.half_depth

    @property
    def frames(self) -> tuple[Level, ...]:
        """Every level from the bottom frame up."""
        return (Level(), *self.levels) if self.raised else self.levels

    @property
    def shelves(self) -> int:
        """Levels as the user counts them: those above the bottom frame when raised."""
        return len(self.levels)

    def bays_on(self, level: int) -> tuple[bool, ...]:
        """Which bays a level of `frames` spans."""
        return self.frames[level].bays or (True,) * self.bays

    def cut(self, span: float) -> float:
        """Cut length for a centre-to-centre span."""
        return span - self.cube

    def level_z(self, level: int) -> float:
        """Height of a level's connector centres above the foot plug's bottom face; the leveling foot adds to this."""
        bottom = self.plug_collar + self.socket_depth + self.cube / 2
        if level == 0:
            return bottom
        return bottom + sum(self.rise(i) for i in range(1, level + 1))

    def rise(self, level: int) -> float:
        """How far a level of `frames` sits above the one below: the post under it."""
        if level == 0:
            return 0.0
        if level == 1 and self.raised:
            return self.leg
        return self.half_post if self.frames[level].kind == "half" else self.pitch

    @property
    def half_post(self) -> float:
        """Spacing of a half level."""
        return self.pitch if self.half_pitch is None else self.half_pitch

    def position(self, node: Node) -> tuple[float, float, float]:
        """Connector centre of a node."""
        column, row, level = node
        front = self.depth - self.half if row == 2 or (row == 0 and self.frames[level].kind == "half") else 0.0
        return (column * self.bay_width, self.depth if row == 1 else front, self.level_z(level))


@dataclass(frozen=True)
class Pipe:
    """One cut piece of conduit between two nodes."""

    use: str
    span: float
    start: Node
    end: Node


@dataclass(frozen=True)
class Bar:
    """One ballast cross member: a bar from the front width rail to the back one at `x`, on the bottom frame at height `z`."""

    x: float
    y0: float
    y1: float
    z: float


def ballast_bars(p: Params) -> tuple[Bar, ...]:
    """Two bars in each bay, a block width apart and centred in it, each with a sliding clamp at both ends."""
    if not p.ballast:
        return ()
    z = p.level_z(0)
    return tuple(Bar(bay * p.bay_width + p.bay_width / 2 + side * p.block_width, 0.0, p.depth, z)
                 for bay in range(p.bays) for side in (-0.5, 0.5))


def ballast_misfits(p: Params) -> list[str]:
    """Why the cinder block does not sit on the ballast shelf, in mm; empty when it fits or there is no ballast.

    The shelf itself (bars and clamps) is still built: these only say the block will not go in (#52).
    """
    if not p.ballast:
        return []
    out: list[str] = []
    if p.block_length > p.bay_width - p.cube:  # it lies across the bay and must clear the posts' connectors
        out.append(f"a {p.block_length:g} mm block does not fit between the corner connectors of a {p.bay_width:g} mm bay")
    if p.block_length < p.block_width + p.conduit_od:  # the bars sit a block width apart, under the block
        out.append("the block must be longer than wide by a conduit's width, or the bars are not under it")
    if p.block_height > p.cut(p.leg):
        out.append(f"a {p.block_height:g} mm block is taller than the {p.cut(p.leg):g} mm opening under the first shelf")
    return out


def pieces(p: Params) -> list[tuple[str, float]]:
    """Every piece of conduit as (use, centre-to-centre span): the pipes and the ballast bars."""
    return [(pipe.use, pipe.span) for pipe in pipes(p)] + [("ballast bar", bar.y1 - bar.y0) for bar in ballast_bars(p)]


SOCKET_BORE = 18.2  # the printed sockets, mm
SCREW_LENGTHS = (3, 4, 5, 6, 8, 10, 12, 16, 20)  # standard M3 set screw lengths, mm
SCREW_BITE = 1.0  # how far the screw's point must reach beyond the wall to grip the conduit, mm


def m3_screws(p: Params) -> dict[str, int]:
    """M3 set screws to hold the rack: one per socket with conduit in it, a sliding clamp's through bore counted once.

    `length_mm` is the shortest standard length that clears a socket wall and still bites the conduit.
    """
    ends = sum(len(d) for d in directions(p).values()) + 2 * len(ballast_bars(p))  # sockets in use, and the bars' own ends
    counts = part_counts(p)
    clamps = counts.get(CLAMP, 0)
    need = (p.cube - SOCKET_BORE) / 2 + SCREW_BITE
    return {"ends": ends, "clamps": clamps, "count": ends + clamps,
            "length_mm": next(n for n in SCREW_LENGTHS if n >= need)}


def column_top(p: Params, column: int) -> int:
    """Highest level of `frames` that uses a post column, or -1."""
    used = [lv for lv in range(len(p.frames)) if any(p.bays_on(lv)[max(column - 1, 0):column + 1])]
    return used[-1] if used else -1


def _clamped(p: Params, column: int) -> int | None:
    """Level whose depth rail carries the clamp under this column's half-level front post, if it has one."""
    full = sum(level.kind == "full" for level in p.frames)
    return full - 1 if column_top(p, column) >= full else None


@cache
def nodes(p: Params) -> tuple[Node, ...]:
    """Every connector and clamp position."""
    out: list[Node] = []
    for c in range(p.bays + 1):
        out += [(c, r, lv) for r in (0, 1) for lv in range(column_top(p, c) + 1)]
        clamp = _clamped(p, c)
        if clamp is not None:
            out.append((c, 2, clamp))
    return tuple(out)


@cache
def pipes(p: Params) -> tuple[Pipe, ...]:
    """Every piece of conduit."""
    out: list[Pipe] = []
    for lv in range(len(p.frames)):
        for b, on in enumerate(p.bays_on(lv)):
            if on:
                out += [Pipe("width rail", p.bay_width, (b, r, lv), (b + 1, r, lv)) for r in (0, 1)]
    for c in range(p.bays + 1):
        top, clamp = column_top(p, c), _clamped(p, c)
        for lv in range(top + 1):
            half = p.frames[lv].kind == "half"
            out.append(Pipe("half depth rail" if half else "depth rail", p.half if half else p.depth, (c, 0, lv), (c, 1, lv)))
            if lv == top:
                continue
            use = "leg" if lv == 0 and p.raised else "vertical"
            span = p.level_z(lv + 1) - p.level_z(lv)
            for r in (0, 1):
                out.append(Pipe(use, round(span, 6), (c, 2 if r == 0 and lv == clamp else r, lv), (c, r, lv + 1)))
    log.debug("model has %d pipes", len(out))
    return tuple(out)


def directions(p: Params) -> dict[Node, set[Direction]]:
    """Which way conduit leaves each node."""
    out: dict[Node, set[Direction]] = {n: set() for n in nodes(p)}
    for pipe in pipes(p):
        a, b = p.position(pipe.start), p.position(pipe.end)
        d = [(y - x > 1e-6) - (x - y > 1e-6) for x, y in zip(a, b, strict=True)]
        out[pipe.start].add((d[0], d[1], d[2]))
        out[pipe.end].add((-d[0], -d[1], -d[2]))
    return out


@cache
def socket_directions(p: Params) -> dict[Node, set[Direction]]:
    """Sockets each connector must present: its conduit, plus a downward one on the bottom frame for the foot plug.

    Cached: do not change the result.
    """
    return {n: d | {(0, 0, -1)} if n[2] == 0 and n[1] != 2 else d for n, d in directions(p).items()}


def kind_for(needed: set[Direction]) -> str:
    """The connector that has exactly these socket directions."""
    if len(needed) >= 4:
        return "5-way" if len(needed) == 5 else "4-way tee"
    if len(needed) == 2:
        return "elbow"
    return "tee" if any((-x, -y, -z) in needed for x, y, z in needed) else "3-way"


def connector_kind(p: Params, node: Node) -> str:
    """The printed part at a node."""
    return CLAMP if node[1] == 2 else kind_for(socket_directions(p)[node])


def part_counts(p: Params) -> dict[str, int]:
    """Printed parts."""
    kinds = Counter(connector_kind(p, n) for n in nodes(p))
    kinds[CLAMP] += 2 * len(ballast_bars(p))  # a sliding clamp at each end of every ballast bar
    out = {kind: kinds[kind] for kind in ("3-way", "4-way tee", "5-way")}
    out |= {kind: kinds[kind] for kind in ("tee", "elbow", CLAMP) if kinds[kind]}
    return out | {"foot plug": sum(n[2] == 0 and n[1] != 2 for n in nodes(p))}


@dataclass(frozen=True)
class CutRow:
    """One line of the cut list."""

    span: float
    cut: float
    qty: int
    uses: tuple[str, ...]


def cut_list(p: Params) -> list[CutRow]:
    """Pieces grouped by length, longest first."""
    qty: Counter[float] = Counter()
    uses: dict[float, list[str]] = {}
    for use, piece in pieces(p):
        span = round(piece, 6)
        qty[span] += 1
        if use not in uses.setdefault(span, []):
            uses[span].append(use)
    return [CutRow(s, p.cut(s), qty[s], tuple(sorted(uses[s]))) for s in sorted(qty, reverse=True)]


def sticks_used(p: Params) -> float:
    """Conduit and kerfs as a fraction of sticks; `len(pack(p))` is the number to buy."""
    return sum(p.cut(span) + p.kerf for _, span in pieces(p)) / p.stick


def spool_capacity(p: Params, width: float) -> dict[str, int]:
    """Spools of this width that stand side by side between the connectors, on the full and on the half shelves."""
    out = {"full": 0, "half": 0}
    for level in range(1 if p.raised else 0, len(p.frames)):  # the raised bottom frame is not a shelf
        out[p.frames[level].kind] += sum(p.bays_on(level)) * int(p.cut(p.bay_width) // width)
    return out


def add_bay(levels: tuple[Level, ...], bays: int) -> tuple[Level, ...]:
    """The levels with one more bay: it copies the height most bays have (a tie goes to the rightmost) and sits beside them."""
    patterns = [tuple(level.bays is None or level.bays[b] for level in levels) for b in range(bays)]
    most = max(patterns.count(x) for x in patterns)
    source = max(b for b, x in enumerate(patterns) if patterns.count(x) == most)
    out = []
    for level, on in zip(levels, patterns[source], strict=True):
        switches = [level.bays is None or level.bays[b] for b in range(bays)]
        switches.insert(source + 1, on)
        out.append(Level(level.kind, None if all(switches) else tuple(switches)))
    return tuple(out)


def spool_fit(diameter: float, rail_spacing: float, pitch: float, rail_od: float = Params.conduit_od) -> dict[str, float] | None:
    """How a spool rests across two rails `rail_spacing` apart (centres), or None if it drops between them."""
    reach, half = diameter / 2 + rail_od / 2, rail_spacing / 2
    if reach <= half:
        return None
    up = math.sqrt(reach**2 - half**2)  # spool centre above the rail centres
    return {"above_rail_centres": up, "top": up + diameter / 2, "room": pitch - rail_od / 2 - up - diameter / 2}


def pack(p: Params) -> list[list[float]]:
    """First-fit-decreasing packing of cuts onto sticks, one kerf between pieces."""
    sticks: list[list[float]] = []
    for length in sorted((p.cut(span) for _, span in pieces(p)), reverse=True):
        for stick in sticks:
            if sum(stick) + len(stick) * p.kerf + length <= p.stick:
                stick.append(length)
                break
        else:
            sticks.append([length])
    return sticks

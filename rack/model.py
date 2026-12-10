"""The rack as data: nodes (connectors and feet) and the conduit pieces between them.

Every count, cut length and diagram is derived from this model. Axes: x is width, y is depth (front to back), z is up. Units are mm.
"""
import logging
from collections import Counter
from dataclasses import dataclass

log = logging.getLogger(__name__)

INCH = 25.4
Node = tuple[int, int, int]  # (post column, row: 0 front / 1 back, level: 0 = bottom frame)
Direction = tuple[int, int, int]


@dataclass(frozen=True)
class Params:
    """Design inputs. Spans are centre-to-centre."""

    bays: int = 2
    shelves: int = 4
    bay_width: float = 18 * INCH
    depth: float = 6 * INCH + 26.0  # 6" cut: seats a spool at about the height the printed-bracket rack did
    leg: float = 18 * INCH  # bottom frame to shelf 1
    pitch: float = 12 * INCH  # shelf to shelf
    stub: float = 4 * INCH  # nominal span of the bottom-connector-to-foot-cap piece
    conduit_od: float = 17.93
    cube: float = 26.0  # connector centre block; conduit seats against its faces
    socket_depth: float = 26.0
    cap_height: float = 55.0  # foot cap, from the drafted design (not yet in this repo)
    cap_socket_depth: float = 30.0
    stick: float = 120 * INCH
    kerf: float = INCH / 8

    def __post_init__(self) -> None:
        if self.bays < 1 or self.shelves < 1:
            raise ValueError("bays and shelves must be at least 1")
        arm = self.cube / 2 + self.socket_depth
        minimum = dict.fromkeys(("bay_width", "depth", "leg", "pitch"), 2 * arm)  # closer, and two connectors collide
        minimum["stub"] = self.cube + self.socket_depth + self.cap_socket_depth  # seats in the connector and the cap
        for name, low in minimum.items():
            if not low <= getattr(self, name) <= self.stick + self.cube:
                raise ValueError(f"{name} must be at least {low:g} mm and cut from one stick")

    def cut(self, span: float) -> float:
        """Cut length for a centre-to-centre span."""
        return span - self.cube

    def level_z(self, level: int) -> float:
        """Height of a level's connector centres above the foot-cap base."""
        bottom = self.cap_height - self.cap_socket_depth + self.cut(self.stub) + self.cube / 2
        return bottom if level == 0 else bottom + self.leg + (level - 1) * self.pitch

    def position(self, node: Node) -> tuple[float, float, float]:
        """Connector centre of a node."""
        column, row, level = node
        return (column * self.bay_width, row * self.depth, self.level_z(level))


@dataclass(frozen=True)
class Pipe:
    """One cut piece of conduit. `end` is None for a foot stub, which runs down into a cap."""

    use: str
    span: float
    start: Node
    end: Node | None


def nodes(p: Params) -> list[Node]:
    """Every connector position."""
    return [(c, r, lv) for c in range(p.bays + 1) for r in (0, 1) for lv in range(p.shelves + 1)]


def pipes(p: Params) -> list[Pipe]:
    """Every piece of conduit."""
    out: list[Pipe] = []
    for c, r, lv in nodes(p):
        if c < p.bays:
            out.append(Pipe("width rail", p.bay_width, (c, r, lv), (c + 1, r, lv)))
        if r == 0:
            out.append(Pipe("depth rail", p.depth, (c, r, lv), (c, 1, lv)))
        if lv < p.shelves:
            use, span = ("leg", p.leg) if lv == 0 else ("vertical", p.pitch)
            out.append(Pipe(use, span, (c, r, lv), (c, r, lv + 1)))
        if lv == 0:
            out.append(Pipe("foot stub", p.stub, (c, r, lv), None))
    log.debug("model has %d pipes", len(out))
    return out


def directions(p: Params) -> dict[Node, set[Direction]]:
    """Which way conduit leaves each node."""
    out: dict[Node, set[Direction]] = {n: set() for n in nodes(p)}
    for pipe in pipes(p):
        if pipe.end is None:
            out[pipe.start].add((0, 0, -1))
            continue
        d = [(b > a) - (b < a) for a, b in zip(pipe.start, pipe.end, strict=True)]
        out[pipe.start].add((d[0], d[1], d[2]))
        out[pipe.end].add((-d[0], -d[1], -d[2]))
    return out


def socket_directions(p: Params) -> dict[Node, set[Direction]]:
    """Sockets each connector must present: its conduit plus the full vertical pair, so a spare socket points up, never sideways."""
    return {n: d | {(0, 0, 1), (0, 0, -1)} for n, d in directions(p).items()}


def connector_kind(p: Params, node: Node) -> str:
    """Corner posts take a 4-way tee, middle posts a 5-way. Top-level upward sockets stay empty."""
    return "4-way tee" if node[0] in (0, p.bays) else "5-way"


def part_counts(p: Params) -> dict[str, int]:
    """Printed parts."""
    kinds = Counter(connector_kind(p, n) for n in nodes(p))
    return {"4-way tee": kinds["4-way tee"], "5-way": kinds["5-way"], "foot cap": 2 * (p.bays + 1)}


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
    for pipe in pipes(p):
        qty[pipe.span] += 1
        if pipe.use not in uses.setdefault(pipe.span, []):
            uses[pipe.span].append(pipe.use)
    return [CutRow(s, p.cut(s), qty[s], tuple(sorted(uses[s]))) for s in sorted(qty, reverse=True)]


def pack(p: Params) -> list[list[float]]:
    """First-fit-decreasing packing of cuts onto sticks, one kerf between pieces."""
    sticks: list[list[float]] = []
    for length in sorted((p.cut(pipe.span) for pipe in pipes(p)), reverse=True):
        for stick in sticks:
            if sum(stick) + len(stick) * p.kerf + length <= p.stick:
                stick.append(length)
                break
        else:
            sticks.append([length])
    return sticks

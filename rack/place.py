"""Turn a printed part so its sockets face the conduit. Standard library only, so the page can run it."""
import itertools

Direction = tuple[int, int, int]


def rotations() -> list[tuple[Direction, Direction, Direction]]:
    """The 24 proper rotations of a cube (no mirrors), as rows."""
    out = []
    for perm in itertools.permutations(range(3)):
        parity = 1 if perm in ((0, 1, 2), (1, 2, 0), (2, 0, 1)) else -1
        for signs in itertools.product((-1, 1), repeat=3):
            if parity * signs[0] * signs[1] * signs[2] > 0:
                rows = [(signs[r] * (perm[r] == 0), signs[r] * (perm[r] == 1), signs[r] * (perm[r] == 2)) for r in range(3)]
                out.append((rows[0], rows[1], rows[2]))
    return out


def _turn(rotation: tuple[Direction, Direction, Direction], v: Direction) -> Direction:
    x, y, z = (sum(a * b for a, b in zip(row, v, strict=True)) for row in rotation)
    return (x, y, z)


def matrix(part: dict, needed: set[Direction], position: tuple[float, float, float], axis: Direction | None = None) -> list[list[float]]:
    """4x4 transform putting `part` at `position` with a socket facing every direction in `needed`.

    `part` is an entry of models/parts.json. `axis` is the way a sliding part's through bore must run (either sense).
    """
    for rotation in rotations():
        if not needed <= {_turn(rotation, (s[0], s[1], s[2])) for s in part["sockets"]}:
            continue
        if axis is not None and _turn(rotation, (part["axis"][0], part["axis"][1], part["axis"][2])) not in (
                axis, (-axis[0], -axis[1], -axis[2])):
            continue
        centre = [sum(a * b for a, b in zip(row, part["centre"], strict=True)) for row in rotation]
        out = [[float(v) for v in row] + [position[i] - centre[i]] for i, row in enumerate(rotation)]
        return [*out, [0.0, 0.0, 0.0, 1.0]]
    raise ValueError(f"no turn of this part covers {sorted(needed)}")

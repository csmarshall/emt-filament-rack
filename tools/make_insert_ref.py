"""Reference model of the screw-in insert nut (not for printing), narrow lead end on z=0.

Caliper values are Charles's (2026-12-10); values marked "assumed" have not been measured.

Usage: uv run python -m tools.make_insert_ref [--thread-height 1.39] [--out DIR]
"""
import argparse
import itertools
import logging
import math
from collections.abc import Callable
from pathlib import Path

import cadquery as cq
from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.TCollection import TCollection_HAsciiString

from rack import log as rack_log

log = logging.getLogger("insert_ref")

ROOT = Path(__file__).resolve().parent.parent
HILLMAN_REF = "881673"
PRODUCT_URL = "https://shop.hillmangroup.com/product/screw-in-wood-insert-nut-1420x20mm/01tTU000008Xnx3YAC"
PRODUCT_NAME = f"Hillman {HILLMAN_REF} screw-in insert nut 1/4-20 x 20 mm"
LENGTH = 20.0
CORE_WIDE_D = 8.9
CORE_NARROW_D = 7.5
THREAD_FROM_WIDE = 1.0  # thread starts this far from the wide end
THREAD_FROM_NARROW = 2.5  # and stops this far short of the narrow end
THREAD_BASE = 1.6
THREAD_HEIGHT = 1.66  # off the tapered body
PETALS = 4  # the thread is interrupted into four lobes, seen from above
PETAL_WIDTH = 5.6  # each lobe, seen from the side, taken where it leaves the body
PETAL_TIP_WIDTH = 4.0  # assumed, judged from Charles's end-on photo: the tips are broad and blunt
STEPS_PER_TURN = 144  # facets round the helix; a multiple of PETALS, so lobe centres and gaps are hit exactly
PITCH = 12.3 / 4  # measured over the tips of the first and fifth lobes on one side
FULL_TURNS = 5  # five full lobes on each side
LEAD_WIDTH = 2.45  # the part lobe that starts the cut, at the narrow end
LEAD_BASE = 1.0  # its thickness along the axis where it is largest
LEAD_RISE = 0.5  # and how far it stands off the body there, tapering to a point
# 1/4-20 UNC internal thread (standard sizes).
TAP_MAJOR_D = 0.25 * 25.4
TAP_PITCH = 25.4 / 20
TAP_MINOR_D = TAP_MAJOR_D - 1.0825 * TAP_PITCH
HEX_FLATS = 6.14  # across the flats of the drive socket
HEX_DEPTH = 3.1  # from the wide end; the 1/4-20 thread runs from there to the narrow end
SINK = 0.05  # thread root buried in the core so the two fuse


def core_radius(z: float) -> float:
    """Radius of the tapered body at height z."""
    return CORE_NARROW_D / 2 + (CORE_WIDE_D - CORE_NARROW_D) / 2 * z / LENGTH


def lobe_rise(angle: float, core: float, height: float) -> float:
    """How far the thread stands off a body of radius `core` at this angle.

    Seen from the end each lobe is a blunt trapezoid: PETAL_WIDTH where it leaves the body, a broad PETAL_TIP_WIDTH
    arc `height` further out, straight flanks between.
    """
    step = 2 * math.pi / PETALS
    theta = abs((angle + step / 2) % step - step / 2)
    tip = core + height
    base_x, base_y = math.sqrt(core**2 - (PETAL_WIDTH / 2) ** 2), PETAL_WIDTH / 2
    tip_x, tip_y = math.sqrt(tip**2 - (PETAL_TIP_WIDTH / 2) ** 2), PETAL_TIP_WIDTH / 2
    if theta <= math.atan2(tip_y, tip_x):
        return height
    if theta >= math.atan2(base_y, base_x):
        return 0.0
    # Where the ray at theta crosses the flank from the base corner to the tip corner.
    slope = math.tan(theta)
    along = (slope * base_x - base_y) / ((tip_y - base_y) - slope * (tip_x - base_x))
    x = base_x + along * (tip_x - base_x)
    return max(0.0, x / math.cos(theta) - core)


Profile = Callable[[float, float], tuple[tuple[float, float], ...]]


def helical_ridge(start: float, end: float, pitch: float, profile: Profile, phase: float = 0.0) -> cq.Solid:
    """Right-hand triangular ridge, facet by facet, starting at angle `phase`.

    `profile(z, angle)` gives three (z offset, radius) corners.
    """
    count = math.ceil((end - start) / pitch * STEPS_PER_TURN)
    rings = []
    for i in range(count + 1):
        z = start + (end - start) * i / count
        angle = phase + 2 * math.pi * (z - start) / pitch
        rings.append([cq.Vector(r * math.cos(angle), r * math.sin(angle), z + dz) for dz, r in profile(z, angle)])
    triangles = [rings[0], rings[-1][::-1]]
    for near, far in itertools.pairwise(rings):
        for k in range(3):
            n = (k + 1) % 3
            triangles += [[near[k], far[k], far[n]], [near[k], far[n], near[n]]]
    faces = [cq.Face.makeFromWires(cq.Wire.makePolygon(t, close=True)) for t in triangles]
    return cq.Solid.makeSolid(cq.Shell.makeShell(faces)).fix()


def lobe_half_angle() -> float:
    """Half the angle a full lobe covers where it leaves the body."""
    return math.asin(PETAL_WIDTH / 2 / core_radius(LENGTH / 2))


def thread_layout() -> tuple[float, float, float, float]:
    """Angles of the lead tip, lead end and last lobe end (first full lobe centred on 0), and the pitch."""
    lead_end = -lobe_half_angle() - math.radians(2)  # a sliver of bare body before the first full lobe
    lead_tip = lead_end - 2 * math.asin(LEAD_WIDTH / 2 / core_radius(THREAD_FROM_NARROW))
    last = 2 * math.pi * (FULL_TURNS - 1 / PETALS) + lobe_half_angle()
    return lead_tip, lead_end, last, PITCH


def thread(height: float) -> list[cq.Solid]:
    """The lead tooth and the lobed thread, both on one helix."""
    lead_tip, lead_end, last, pitch = thread_layout()
    origin = THREAD_FROM_NARROW - THREAD_BASE / 2  # lower flank of a full-size tooth at the lead tip

    def height_at(angle: float) -> float:
        return origin + pitch * (angle - lead_tip) / (2 * math.pi)

    def full(z: float, angle: float) -> tuple[tuple[float, float], ...]:
        rise = lobe_rise(angle, core_radius(z + THREAD_BASE / 2), height)
        corners = ((0.0, -SINK), (THREAD_BASE / 2, rise), (THREAD_BASE, -SINK))
        return tuple((dz, core_radius(z + dz) + out) for dz, out in corners)

    def lead(z: float, angle: float) -> tuple[tuple[float, float], ...]:
        grown = max(0.05, min(1.0, (angle - lead_tip) / (lead_end - lead_tip)))  # not quite 0, which would be degenerate
        base = LEAD_BASE * grown
        low = (THREAD_BASE - base) / 2  # keeps its crest on the same helix as the full lobes
        corners = ((low, -SINK), (THREAD_BASE / 2, LEAD_RISE * grown), (low + base, -SINK))
        return tuple((dz, core_radius(z + dz) + out) for dz, out in corners)

    first = -lobe_half_angle()
    return [helical_ridge(height_at(lead_tip), height_at(lead_end), pitch, lead, lead_tip),
            helical_ridge(height_at(first), height_at(last), pitch, full, first)]


def tapped_thread() -> cq.Solid:
    """The 1/4-20 thread's teeth, pointing into the bore from the narrow end up to the drive socket."""
    base = TAP_PITCH * 0.875  # sharp-V root truncated to the UNC flat
    teeth = ((0.0, TAP_MAJOR_D / 2 + SINK), (base / 2, TAP_MINOR_D / 2), (base, TAP_MAJOR_D / 2 + SINK))
    return helical_ridge(0.0, LENGTH - HEX_DEPTH - base, TAP_PITCH, lambda _z, _angle: teeth)


def insert(height: float = THREAD_HEIGHT) -> cq.Shape:
    """Body, lobed thread, through bore and the drive hex in the wide end."""
    body = cq.Solid.makeCone(CORE_NARROW_D / 2, CORE_WIDE_D / 2, LENGTH)
    bore = cq.Solid.makeCylinder(TAP_MAJOR_D / 2, LENGTH - HEX_DEPTH)  # the hex flats sit inside the thread diameter
    drive = (cq.Workplane("XY").workplane(offset=LENGTH - HEX_DEPTH).polygon(6, HEX_FLATS / math.cos(math.pi / 6))
             .extrude(HEX_DEPTH).val())
    assert isinstance(drive, cq.Shape)
    return body.fuse(*thread(height)).cut(bore).fuse(tapped_thread()).cut(drive)


def write_step(part: cq.Shape, path: Path) -> None:
    """STEP with the Hillman reference and product page in the product name and file header."""
    writer = STEPControl_Writer()  # constructing it registers the STEP settings
    Interface_Static.SetCVal_s("write.step.product.name", PRODUCT_NAME)
    if writer.Transfer(part.wrapped, STEPControl_AsIs) != IFSelect_RetDone:
        raise RuntimeError("STEP transfer failed")
    header = APIHeaderSection_MakeHeader(writer.Model())
    header.SetName(TCollection_HAsciiString(PRODUCT_NAME))
    note = f"Hillman# {HILLMAN_REF}. {PRODUCT_URL} Reference model from hand measurements, not a manufacturer drawing."
    header.SetDescriptionValue(1, TCollection_HAsciiString(note))
    if writer.Write(str(path)) != IFSelect_RetDone:
        raise RuntimeError(f"could not write {path}")


def main() -> None:
    """Write STL and STEP."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--thread-height", type=float, default=THREAD_HEIGHT)
    ap.add_argument("--out", type=Path, default=ROOT / "models")
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    part = insert(args.thread_height)
    log.info("outer pitch %.3f mm", thread_layout()[3])
    log.info("valid=%s solids=%d box=%s", part.isValid(), len(part.Solids()),
             [round(v, 2) for v in (part.BoundingBox().xlen, part.BoundingBox().ylen, part.BoundingBox().zlen)])
    args.out.mkdir(parents=True, exist_ok=True)
    stl, step = args.out / "insert_reference.stl", args.out / "insert_reference.step"
    cq.exporters.export(part, str(stl), tolerance=0.01, angularTolerance=0.1)
    write_step(part, step)
    log.info("wrote %s and %s", stl, step)


if __name__ == "__main__":
    main()

"""Foot plug (holds a 1/4-20 screw-in insert nut in a bottom connector socket) and its pilot-hole coupon.

The plug presses up into the socket on six crush ribs until its collar meets the socket mouth. The insert (Hillman 881673, 1/4-20 x 20 mm,
headless, hex drive) screws into the bore from below, and the leveling foot threads into the insert.

Usage: uv run python -m tools.make_foot_plug [--pilot 8.0] [--out DIR]
"""
import argparse
import logging
from pathlib import Path

import cadquery as cq

from rack import log as rack_log
from rack.model import Params

log = logging.getLogger("foot_plug")

ROOT = Path(__file__).resolve().parent.parent
STEM_D = 17.7  # clear of the tightest socket face (17.90 across, 5-way); the ribs do the gripping
RIB_TIP_D = 18.15  # 0.15 over the 18.00 bore; a starting guess until printed
RIB_COUNT = 6
RIB_WIDTH = 1.0
END_GAP = 0.5  # plug stops short of the socket floor so the collar seats first
COLLAR_D = 26.0  # matches the connector arm
CHAMFER = 1.0
PILOT = 8.0  # Hillman lists a 5/16" (7.94 mm) drill for wood; confirm in plastic with the coupon
COUPON_PILOTS = tuple(7.0 + 0.25 * i for i in range(9))
COUPON_PITCH = 18.0
COUPON_THICKNESS = 22.0


def plug(p: Params, pilot: float = PILOT, ribs: bool = True) -> cq.Workplane:
    """Collar on z=0 (bed face and foot side), ribbed stem above it, bored right through."""
    height = p.socket_depth - END_GAP
    collar = cq.Workplane("XY").circle(COLLAR_D / 2).extrude(p.plug_collar)
    stem = cq.Workplane("XY").workplane(offset=p.plug_collar).circle(STEM_D / 2).extrude(height).faces(">Z").chamfer(CHAMFER)
    if ribs:
        # Trimmed to a chamfered cylinder so the rib ends lead into the socket.
        envelope = cq.Workplane("XY").workplane(offset=p.plug_collar).circle(RIB_TIP_D / 2).extrude(height).faces(">Z").chamfer(CHAMFER)
        for i in range(RIB_COUNT):
            rib = (cq.Workplane("XY").workplane(offset=p.plug_collar).center(RIB_TIP_D / 4, 0).rect(RIB_TIP_D / 2, RIB_WIDTH)
                   .extrude(height).rotate((0, 0, 0), (0, 0, 1), 360 / RIB_COUNT * i))
            stem = stem.union(rib.intersect(envelope))
    bore = cq.Workplane("XY").circle(pilot / 2).extrude(p.plug_collar + p.socket_depth)
    return collar.union(stem).cut(bore).clean()


def coupon() -> cq.Workplane:
    """A bar with nine pilot holes, 7.0 to 9.0 mm; the clipped corner marks the 7.0 mm end."""
    length = COUPON_PITCH * len(COUPON_PILOTS)
    bar = cq.Workplane("XY").box(length, COUPON_PITCH, COUPON_THICKNESS, centered=(False, False, False))
    for i, pilot in enumerate(COUPON_PILOTS):
        hole = cq.Workplane("XY").center(COUPON_PITCH * (i + 0.5), COUPON_PITCH / 2).circle(pilot / 2).extrude(COUPON_THICKNESS)
        bar = bar.cut(hole)
    corner = cq.Workplane("XY").polyline([(0, 0), (5, 0), (0, 5)]).close().extrude(COUPON_THICKNESS)
    return bar.cut(corner)


def main() -> None:
    """Write STL and STEP for both parts."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pilot", type=float, default=PILOT)
    ap.add_argument("--out", type=Path, default=ROOT / "models")
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, part in (("foot_plug", plug(Params(), args.pilot)), ("insert_coupon", coupon())):
        for suffix in ("stl", "step"):
            path = args.out / f"{name}.{suffix}"
            cq.exporters.export(part, str(path))
            log.info("wrote %s", path)


if __name__ == "__main__":
    main()

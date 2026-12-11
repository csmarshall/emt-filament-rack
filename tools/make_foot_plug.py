"""Foot plug: a threaded housing for the screw-in insert that presses into a bottom connector socket.

The cavity is the negative of the insert reference model (tools/make_insert_ref.py). The insert screws in from the
bottom, narrow end first, by its hex, until its narrow end meets a lip and its wide end sits just inside the collar face. A clearance
hole runs on through the top so the leveling foot's 1/4-20 stud can pass into the socket.

Usage: uv run python -m tools.make_foot_plug [--pitch 3.075] [--out DIR]
"""
import argparse
import logging
from pathlib import Path

import cadquery as cq

from rack import log as rack_log
from rack.model import Params
from tools import make_insert_ref as insert

log = logging.getLogger("foot_plug")

ROOT = Path(__file__).resolve().parent.parent
RECESS = 0.5  # the insert's wide end sits this far inside the collar face, so the foot bears on plastic
STOP_D = 7.0  # lip the insert's 7.5 mm narrow end comes up against; the closest plastic to the 6.35 stud
STOP_HEIGHT = 1.0
STEM_D = 17.7  # clear of the tightest socket face (17.90 across, 5-way); the ribs do the gripping
RIB_TIP_D = 18.35  # 0.15 over the 18.20 bore of the modified connectors; a starting guess until printed
RIB_COUNT = 6
RIB_WIDTH = 1.0
END_GAP = 0.5  # plug stops short of the socket floor so the collar seats first
COLLAR_D = 26.0  # matches the connector arm
CHAMFER = 1.0
THREAD_CLEARANCE = 0.2  # radial, between insert and printed cavity; a starting guess until printed
AXIAL_CLEARANCE = 0.25  # extra groove width along the axis
STUD_HOLE_D = 7.5  # over the 6.35 stud with room to spare, so its thread never touches plastic


def insert_cavity(pitch: float) -> list[cq.Shape]:
    """What to cut away, in plug coordinates: collar face on z=0, the insert's wide end RECESS inside it.

    The lobes sweep every angle on the way in, so the groove is a continuous full-height helix.
    """
    lead_tip, _, _, _ = insert.thread_layout()
    width = insert.THREAD_BASE + AXIAL_CLEARANCE
    crest = insert.THREAD_HEIGHT + THREAD_CLEARANCE

    def profile(z: float, _angle: float) -> tuple[tuple[float, float], ...]:
        corners = ((0.0, 0.0), (width / 2, crest), (width, 0.0))
        return tuple((dz, insert.core_radius(z + dz) + THREAD_CLEARANCE + out - (insert.SINK if out == 0.0 else 0.0))
                     for dz, out in corners)

    # Same start and phase as the insert's own thread, run on past its wide end so the groove opens at the face.
    start = insert.THREAD_FROM_NARROW - insert.THREAD_BASE / 2 - AXIAL_CLEARANCE / 2
    groove = insert.helical_ridge(start, insert.LENGTH + pitch, pitch, profile, lead_tip)
    body = cq.Solid.makeCone(insert.core_radius(0) + THREAD_CLEARANCE, insert.core_radius(insert.LENGTH) + THREAD_CLEARANCE, insert.LENGTH)
    # Turned over (a rotation, so the thread stays right-handed) to put the wide end on z=0.
    mouth = cq.Solid.makeCylinder(insert.core_radius(insert.LENGTH) + THREAD_CLEARANCE, RECESS)
    seated = [shape.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180).translate(cq.Vector(0, 0, RECESS + insert.LENGTH))
              for shape in (body, groove)]
    return [mouth, *seated]


def plug(p: Params, pitch: float | None = None, ribs: bool = True) -> cq.Workplane:
    """Collar on z=0 (bed face and foot side), ribbed stem above it, threaded cavity and stud hole."""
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
    body = collar.union(stem)
    for shape in insert_cavity(pitch or insert.thread_layout()[3]):
        body = body.cut(cq.Workplane().newObject([shape]))
    # Stud hole: STOP_D at the lip where the insert ends, STUD_HOLE_D from there up.
    top = p.plug_collar + p.socket_depth
    seat = RECESS + insert.LENGTH
    for low, diameter in ((seat - 1, STOP_D), (seat + STOP_HEIGHT, STUD_HOLE_D)):
        body = body.cut(cq.Workplane("XY").workplane(offset=low).circle(diameter / 2).extrude(top - low))
    return body


def main() -> None:
    """Write STL and STEP for the plug."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pitch", type=float, help="thread pitch of the cavity (default: the insert model's)")
    ap.add_argument("--out", type=Path, default=ROOT / "models")
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    args.out.mkdir(parents=True, exist_ok=True)
    part = plug(Params(), args.pitch)
    for suffix in ("stl", "step"):
        path = args.out / f"foot_plug.{suffix}"
        cq.exporters.export(part, str(path))
        log.info("wrote %s", path)

if __name__ == "__main__":
    main()

"""Render the assembled and exploded rack with OpenSCAD, using the real connector STLs.

Foot caps are drawn as a plain 38 mm x cap-height cylinder until the cap model is in the repo.

Usage: uv run python -m tools.make_diagrams [design options] [--out DIR] [--openscad PATH]
"""
import argparse
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from rack import connectors, model
from rack import log as rack_log
from rack.model import Params
from tools.make_cut_sheet import ROOT, add_design_args, params_from

log = logging.getLogger("diagrams")

EXPLODE = 1.35  # node spacing multiplier in the exploded view
CAP_FLANGE = 38.0
COLOURS = {"4-way tee": "[0.95,0.45,0.1]", "5-way": "[0.15,0.45,0.85]", "foot cap": "[0.2,0.2,0.2]"}


def cylinder(a: np.ndarray, b: np.ndarray, d: float, colour: str) -> str:
    """OpenSCAD cylinder from a to b."""
    v = b - a
    length = float(np.linalg.norm(v))
    x, y, z = v / length
    tilt, turn = np.degrees(np.arccos(z)), np.degrees(np.arctan2(y, x))
    return f"color({colour}) translate({a.tolist()}) rotate([0,{tilt},{turn}]) cylinder(h={length}, d={d}, $fn=32);"


def scad(p: Params, spread: float) -> str:
    """The whole rack as OpenSCAD source. spread > 1 pulls the parts apart."""
    lines = []
    needed = model.socket_directions(p)
    for node in model.nodes(p):
        kind = model.connector_kind(p, node)
        pos = np.array(p.position(node)) * spread
        t = connectors.placement(kind, needed[node], tuple(pos.tolist()))
        stl = (connectors.STL_DIR / connectors.FILES[kind]).as_posix()
        lines.append(f'color({COLOURS[kind]}) multmatrix({t.tolist()}) import("{stl}");')
    for pipe in model.pipes(p):
        a = np.array(p.position(pipe.start))
        b = np.array(p.position(pipe.end)) if pipe.end else a - [0, 0, pipe.span]
        along = (b - a) / np.linalg.norm(b - a)
        mid = a + along * (p.cube + p.cut(pipe.span)) / 2
        half = along * p.cut(pipe.span) / 2
        shift = mid * (spread - 1)
        lines.append(cylinder(mid - half + shift, mid + half + shift, p.conduit_od, "[0.72,0.74,0.77]"))
        if pipe.end is None:
            top = np.array([a[0], a[1], p.cap_height]) * spread
            lines.append(cylinder(top - [0, 0, p.cap_height], top, CAP_FLANGE, COLOURS["foot cap"]))
    return "\n".join(lines) + "\n"


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__)
    add_design_args(ap)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--openscad", default=shutil.which("openscad"))
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    if not args.openscad:
        ap.error("openscad not found; pass --openscad")
    p = params_from(args)
    if args.out is None and p != Params():
        ap.error("non-default design: pass --out so the committed images keep showing the default one")
    out = args.out or ROOT / "docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, spread in (("assembled", 1.0), ("exploded", EXPLODE)):
            src = Path(tmp) / f"{name}.scad"
            src.write_text(scad(p, spread))
            png = out / f"rack_{name}.png"
            subprocess.run([args.openscad, "-o", str(png), "--imgsize=1600,1800", "--camera=0,0,0,72,0,28,0", "--autocenter",
                            "--viewall", "--projection=o", "--colorscheme=Tomorrow", str(src)], check=True)
            log.info("wrote %s", png)


if __name__ == "__main__":
    main()

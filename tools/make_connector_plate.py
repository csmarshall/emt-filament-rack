"""First connector test plate for the Snapmaker U1: one of each printed part, in ASA, M3 set screw holes in.

The connectors are printed as modelled (a socket up where there is one, the rest lying horizontal), the foot plug
collar down. About 6% of each connector faces down, mostly the tops of the 18 mm horizontal bores, so the plate turns
tree supports on for the connectors (not the plug); set the support filament in the slicer to whatever releases from ASA.

Usage: uv run python -m tools.make_connector_plate [--profiles DIR] [--out FILE]
"""
import argparse
import logging
from pathlib import Path

import trimesh

from rack import log as rack_log
from tools import make_test_print as plate

log = logging.getLogger("connector_plate")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "connector_test_plate_U1_ASA.3mf"
# Bed positions (mm) in three rows, each part with room for its 5 mm brim inside the U1's 270 mm bed.
LAYOUT = (
    ("3-way", "models/connectors/emt_3_way_m3.stl", (230.0, 70.0)),
    ("4-way_tee", "models/connectors/emt_4_way_tee_m3.stl", (145.0, 70.0)),
    ("5-way", "models/connectors/emt_5_way_m3.stl", (50.0, 70.0)),
    ("tee", "models/connectors/emt_tee_m3.stl", (50.0, 160.0)),
    ("elbow", "models/connectors/emt_elbow_m3.stl", (230.0, 160.0)),
    ("sliding_clamp", "models/connectors/emt_sliding_clamp_m3.stl", (145.0, 160.0)),
    ("foot_plug", "models/foot_plug.stl", (145.0, 225.0)),
)
# The stock Generic ASA settings of the other plates, plus supports for the horizontal bores.
OVERRIDES = {
    **plate.OVERRIDES,
    "enable_support": "1",
    "support_type": "tree(auto)",
    "support_threshold_angle": "45",
    "support_top_z_distance": "0.25",
}


# The plug's cavity has only a 1.9 mm thread groove and a 0.45 mm lip over it: supports there would fill the cavity
# from the bed up and bond into the thread. Everything else keeps the plate's supports.
PER_PART = {"foot_plug": {"enable_support": "0"}}


def plate_parts() -> list[tuple[str, trimesh.Trimesh, tuple[float, float]]]:
    """Name, mesh (centred, on z=0) and bed position of each part."""
    out = []
    for name, path, position in LAYOUT:
        mesh = trimesh.load_mesh(ROOT / path)
        if not mesh.is_watertight:
            raise ValueError(f"{name} is not watertight")
        centre = mesh.bounds.mean(axis=0)
        mesh.apply_translation([-centre[0], -centre[1], -mesh.bounds[0][2]])
        out.append((name, mesh, position))
    return out


def build(out: Path, profiles: Path = plate.APP_PROFILES, connector_walls: int | None = None) -> None:
    """Write the plate. `connector_walls` sets the wall loops of the connectors; the plug keeps its six (its insert wall is 2.6 mm)."""
    per_part = dict(PER_PART)
    if connector_walls is not None:
        walls = {name: {**per_part.get(name, {}), "wall_loops": str(connector_walls)} for name, _, _ in LAYOUT if name != "foot_plug"}
        per_part = {**walls, "foot_plug": {**per_part["foot_plug"], "wall_loops": OVERRIDES["wall_loops"]}}
    plate.write_plate(plate_parts(), profiles, out, OVERRIDES, per_part)


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", type=Path, default=plate.APP_PROFILES, help="Snapmaker profile folder")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--connector-walls", type=int, help="wall loops for the connectors (default: the plate's six)")
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    build(args.out, args.profiles, args.connector_walls)


if __name__ == "__main__":
    main()

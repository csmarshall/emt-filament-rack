"""Write models/parts.json: what the page needs to know to turn each part, read from the connector STLs.

Usage: uv run python -m tools.make_parts_table
"""
import json
import logging
from pathlib import Path

import trimesh

from rack import connectors, model
from rack import log as rack_log

log = logging.getLogger("parts_table")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "parts.json"


def table() -> str:
    """The table as JSON text."""
    out = {}
    for kind in (*connectors.FILES, model.CLAMP):
        part = connectors.part(kind)
        name = f"emt_{kind.replace(' ', '_').replace('-', '_')}_m3.stl"
        out[kind] = {"stl": f"models/connectors/{name}", **part}
    out["foot plug"] = {"stl": "models/foot_plug.stl"}
    for part in out.values():  # size and material of each part, for the footprint and the weight
        mesh = trimesh.load_mesh(ROOT / part["stl"])
        part["bounds"] = [[round(float(v), 3) for v in row] for row in mesh.bounds]
        part["volume_cm3"] = round(float(mesh.volume) / 1000, 3)
    return json.dumps(out, indent=1) + "\n"


def main() -> None:
    """Command-line entry point."""
    rack_log.setup(None)
    OUT.write_text(table())
    log.info("wrote %s", OUT)


if __name__ == "__main__":
    main()

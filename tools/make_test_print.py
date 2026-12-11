"""One Snapmaker U1 test plate (.3mf): one foot plug and the author's test socket with set screw holes, in ASA.

Adapted from tools/make_u1_project.py in csmarshall/filament-rack-addon-brackets. There is no stock ASA-CF preset, so
the plate uses Generic ASA; check the temperatures against your spool's label and use a hardened nozzle.

Usage: uv run python -m tools.make_test_print [--profiles DIR] [--out FILE]
"""
import argparse
import json
import logging
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import trimesh

from rack import log as rack_log

log = logging.getLogger("test_print")

ROOT = Path(__file__).resolve().parent.parent
APP_PROFILES = Path("/Applications/Snapmaker Orca.app/Contents/Resources/profiles/Snapmaker")
PRINTER = "Snapmaker U1 (0.4 nozzle)"
PROCESS = "0.20mm Standard @Snapmaker U1 (0.4 nozzle)"
FILAMENT = "Generic ASA @U1 0.4 nozzle"
SLOTS = 4  # every slot ASA, so any toolhead can be mapped at print time
# Six loops make the plug's wall around the thread solid.
OVERRIDES = {
    "wall_loops": "6",
    "wall_generator": "arachne",
    "sparse_infill_density": "15%",
    "sparse_infill_pattern": "gyroid",
    "bottom_shell_layers": "5",
    "brim_type": "outer_only",
    "brim_width": "5",
}
OBJECT_KEYS = tuple(OVERRIDES)
APP_TAG = "BambuStudio-01.10.01.50"  # newer than the app version and Snapmaker Orca refuses to slice it
# Keys that describe a preset file rather than a setting.
META_KEYS = {"type", "name", "inherits", "from", "setting_id", "instantiation", "filament_id",
             "description", "renamed_from", "version", "url", "is_custom_defined",
             "compatible_printers", "compatible_printers_condition",
             "compatible_prints", "compatible_prints_condition"}
# The "Application" tag is how these slicers recognise a project file; without
# a recognised prefix they load the geometry only.  Snapmaker Orca accepts
# "Snapmaker_Orca-" and "BambuStudio-"; OrcaSlicer and Bambu Studio accept only
# "BambuStudio-" (OrcaSlicer writes that prefix itself), so use the common one.
APP_TAG = "BambuStudio-01.10.01.50"  # newer than the app version and Snapmaker Orca refuses to slice it


def resolve(profile_dir: Path, kind: str, name: str) -> dict:
    """Load a preset and merge in everything it inherits."""
    path = profile_dir / kind / f"{name}.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    parent = data.get("inherits")
    merged = resolve(profile_dir, kind, parent) if parent else {}
    merged.update(data)
    log.debug("resolved %s/%s (%d keys, inherits %s)", kind, name, len(merged), parent)
    return merged


def build_project_settings(profile_dir: Path, overrides: dict | None = None) -> dict:
    """Flattened printer, process and filament settings for the project."""
    printer = resolve(profile_dir, "machine", PRINTER)
    process = resolve(profile_dir, "process", PROCESS)
    filament = resolve(profile_dir, "filament", FILAMENT)
    overrides = OVERRIDES if overrides is None else overrides
    cfg = {k: v for k, v in {**printer, **process, **overrides}.items() if k not in META_KEYS}
    for key in sorted(set(filament) - META_KEYS):
        value = filament[key][0] if isinstance(filament[key], list) and filament[key] else filament[key]
        if isinstance(value, str):
            cfg[key] = [value] * SLOTS
    cfg.update({
        "from": "project",
        "name": "project_settings",
        "version": "01.10.01.50",
        "printer_settings_id": PRINTER,
        "print_settings_id": PROCESS,
        "curr_bed_type": "Textured PEI Plate",
        "filament_settings_id": [FILAMENT] * SLOTS,
        "filament_ids": [filament.get("filament_id", "")] * SLOTS,
        "filament_colour": ["#3A3A3A"] * SLOTS,
        # One entry for the process, one per filament slot, one for the printer.
        "different_settings_to_system": [";".join(overrides)] + [""] * (SLOTS + 1),
        "inherits_group": [""] * (SLOTS + 2),
    })
    return cfg


def plate_parts() -> list[tuple[str, trimesh.Trimesh, tuple[float, float]]]:
    """Name, mesh as printed (centred, on z=0) and bed position of each part."""
    socket = trimesh.load_mesh(ROOT / "models" / "test_socket_m3.stl")
    socket.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))  # mouth up
    parts = [("foot_plug", trimesh.load_mesh(ROOT / "models" / "foot_plug.stl"), (105.0, 135.0)),
             ("test_socket", socket, (175.0, 135.0))]
    for name, mesh, _ in parts:
        if not mesh.is_watertight:
            raise ValueError(f"{name} is not watertight")
        centre = mesh.bounds.mean(axis=0)
        mesh.apply_translation([-centre[0], -centre[1], -mesh.bounds[0][2]])
    return parts


def model_xml(mesh: trimesh.Trimesh, name: str, transform: str) -> str:
    verts = "\n".join(f'     <vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in mesh.vertices)
    tris = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.faces)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">
 <metadata name="Application">{APP_TAG}</metadata>
 <metadata name="BambuStudio:3mfVersion">1</metadata>
 <metadata name="Title">{escape(name)}</metadata>
 <resources>
  <object id="1" name="{escape(name)}" type="model">
   <mesh>
    <vertices>
{verts}
    </vertices>
    <triangles>
{tris}
    </triangles>
   </mesh>
  </object>
 </resources>
 <build>
  <item objectid="1" transform="{transform}"/>
 </build>
</model>
'''


def model_settings_xml(name: str, overrides: dict) -> str:
    """Per-object settings, in the layout Snapmaker Orca writes (Metadata/model_settings.config).

    The object id and the part id both refer to object 1 in 3dmodel.model: a
    plain mesh object is its own single part."""
    settings = "\n".join(f'    <metadata key="{k}" value="{escape(overrides[k])}"/>' for k in overrides)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="1">
    <metadata key="name" value="{escape(name)}"/>
    <metadata key="extruder" value="1"/>
{settings}
    <part id="1" subtype="normal_part">
      <metadata key="name" value="{escape(name)}"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
  </object>
</config>
'''


CONTENT_TYPES = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="config" ContentType="application/octet-stream"/>
</Types>
'''
RELS = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
'''


def combine(parts: list[tuple[str, trimesh.Trimesh, tuple[float, float]]], overrides: dict | None = None,
            per_part: dict[str, dict] | None = None) -> tuple[str, str]:
    """3D model and per-object settings XML for several objects, built from the single-object writers."""
    objects, items, settings = [], [], []
    for number, (name, mesh, (x, y)) in enumerate(parts, 1):
        xml = model_xml(mesh, name, f"1 0 0 0 1 0 0 0 1 {x} {y} 0")
        obj = xml[xml.index("  <object "):xml.index("  </object>\n") + len("  </object>\n")]
        objects.append(obj.replace('<object id="1"', f'<object id="{number}"'))
        items.append(f'  <item objectid="{number}" transform="1 0 0 0 1 0 0 0 1 {x} {y} 0"/>\n')
        cfg = model_settings_xml(name, {**(OVERRIDES if overrides is None else overrides), **(per_part or {}).get(name, {})})
        block = cfg[cfg.index("  <object "):cfg.index("</config>")]
        settings.append(block.replace('<object id="1">', f'<object id="{number}">').replace('<part id="1"', f'<part id="{number}"'))
    first = model_xml(parts[0][1], "test plate", "")
    model = (first[:first.index("  <object ")] + "".join(objects) + " </resources>\n <build>\n" + "".join(items) + " </build>\n</model>\n")
    return model, '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "".join(settings) + "</config>\n"


def write_plate(parts: list[tuple[str, trimesh.Trimesh, tuple[float, float]]], profiles: Path, out: Path,
                overrides: dict | None = None, per_part: dict[str, dict] | None = None) -> None:
    """Save parts, already resting on z=0, as one U1 project."""
    model, settings = combine(parts, overrides, per_part)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/project_settings.config", json.dumps(build_project_settings(profiles, overrides), indent=4))
        z.writestr("Metadata/model_settings.config", settings)
    log.info("wrote %s (%d bytes)", out, out.stat().st_size)



def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", type=Path, default=APP_PROFILES, help="Snapmaker profile folder")
    ap.add_argument("--out", type=Path, default=ROOT / "models" / "test_print_U1_ASA.3mf")
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    write_plate(plate_parts(), args.profiles, args.out)

if __name__ == "__main__":
    main()

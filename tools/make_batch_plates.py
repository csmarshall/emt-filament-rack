"""The balance of the printed parts for a rack, packed onto as few U1 plates as fit, as one multi-plate .3mf.

Counts come from the rack model (default rack), less what the test plate already made (`--have`, default one of each).
Parts keep their orientation (no tilting), sit 22 mm apart so 10 mm brims never touch, and a plate stops filling at
`--max-cm3` of part volume to keep each print near 12 hours.

Usage: uv run python -m tools.make_batch_plates [--out FILE] [--preview PNG] [--have N] [--count "PART=N" ...]
"""
import argparse
import json
import logging
import math
import zipfile
from pathlib import Path

import trimesh

from rack import log as rack_log
from rack.model import Params, part_counts
from tools import make_connector_plate as test_plate
from tools import make_test_print as plate

log = logging.getLogger("batch_plates")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "rack_batch_plates_U1_ASA.3mf"
BED = 270.0
BRIM = 10.0
EDGE = BRIM + 5.0  # part edge to bed edge
GAP = 2 * BRIM + 2.0  # part edge to part edge
MAX_CM3 = 400.0  # part volume per plate; the first plate was 353 cm3 and took 10 h 50 min
LOGICAL_GAP = 1 / 5  # Orca lays plates out on a grid with this much space between
# part_counts name -> test plate LAYOUT name
STL = {"3-way": "3-way", "4-way tee": "4-way_tee", "5-way": "5-way", "tee": "tee", "elbow": "elbow",
       "sliding clamp": "sliding_clamp", "foot plug": "foot_plug"}
PATHS = {name: path for name, path, _ in test_plate.LAYOUT}


def load(name: str) -> trimesh.Trimesh:
    """The part resting on z=0 and centred on x and y."""
    mesh = trimesh.load_mesh(ROOT / PATHS[STL[name]])
    if not mesh.is_watertight:
        raise ValueError(f"{name} is not watertight")
    centre = mesh.bounds.mean(axis=0)
    mesh.apply_translation([-centre[0], -centre[1], -mesh.bounds[0][2]])
    return mesh


def pack(sizes: list[tuple[float, float, float]], max_cm3: float = MAX_CM3) -> list[list[tuple[int, float, float]]]:
    """Shelf-pack (width, depth, cm3) items onto plates; each result entry is (item index, centre x, centre y) from the plate centre."""
    room = BED - 2 * EDGE + GAP  # each item takes its size plus GAP, so the last one's gap hangs over the edge harmlessly
    plates: list[dict] = []

    def place(plate_: dict, index: int, w: float, d: float, cm3: float) -> bool:
        if plate_["cm3"] + cm3 > max_cm3:
            return False
        for shelf in plate_["shelves"]:
            if d <= shelf["depth"] and shelf["used"] + w <= room:
                plate_["items"].append((index, shelf["used"], shelf["y"], w, d))
                shelf["used"] += w
                break
        else:
            y = sum(s["depth"] for s in plate_["shelves"])
            if y + d > room:
                return False
            plate_["shelves"].append({"y": y, "depth": d, "used": w})
            plate_["items"].append((index, 0.0, y, w, d))
        plate_["cm3"] += cm3
        return True

    for index in sorted(range(len(sizes)), key=lambda i: -sizes[i][0] * sizes[i][1]):
        w, d, cm3 = sizes[index]
        w, d = w + GAP, d + GAP
        if not any(place(p, index, w, d, cm3) for p in plates):
            plates.append({"cm3": 0.0, "shelves": [], "items": []})
            if not place(plates[-1], index, w, d, cm3):
                raise ValueError(f"part {index} does not fit an empty plate")
    out = []
    for p in plates:
        # corner of the item's cell is (x, y) from the bottom left of the usable area; centre it on the bed
        out.append([(i, EDGE + x + (w - GAP) / 2, EDGE + y + (d - GAP) / 2) for i, x, y, w, d in p["items"]])
    return out


def origin(index: int, count: int) -> tuple[float, float]:
    """Where plate `index` (from 0) sits in Orca's logical bed grid."""
    value = math.sqrt(count)
    cols = round(value) + (1 if value > round(value) else 0)
    return (index % cols) * BED * (1 + LOGICAL_GAP), -(index // cols) * BED * (1 + LOGICAL_GAP)


def wanted(have: int, counts: dict[str, int] | None = None) -> dict[str, int]:
    """Parts still to print: the rack's counts less `have` of each already made, with `counts` overriding any part."""
    left = {name: n - have for name, n in part_counts(Params()).items()} | (counts or {})
    return {name: n for name, n in left.items() if n > 0}


def build(out: Path, profiles: Path, have: int, max_cm3: float, preview: Path | None = None,
          set_counts: dict[str, int] | None = None) -> list[list[str]]:
    """Write the project; returns the part names on each plate."""
    todo = wanted(have, set_counts)
    meshes = {name: load(name) for name in todo}
    items = [name for name, n in todo.items() for _ in range(n)]
    sizes = [(meshes[n].extents[0], meshes[n].extents[1], meshes[n].volume / 1000) for n in items]
    plates = pack(sizes, max_cm3)
    objects: list[str] = []
    build_items: list[str] = []
    settings: list[str] = []
    instances: list[list[int]] = []
    names: list[list[str]] = []
    number = 0
    counts: dict[str, int] = {}
    for plate_index, placed in enumerate(plates):
        ox, oy = origin(plate_index, len(plates))
        instances.append([])
        names.append([])
        for item, x, y in sorted(placed, key=lambda t: (t[2], t[1])):
            number += 1
            name = items[item]
            counts[name] = counts.get(name, 0) + 1
            label = f"{name.replace(' ', '_')}_{counts[name]}"
            xml = plate.model_xml(meshes[name], label, "")
            obj = xml[xml.index("  <object "):xml.index("  </object>\n") + len("  </object>\n")]
            objects.append(obj.replace('<object id="1"', f'<object id="{number}"'))
            at = f"1 0 0 0 1 0 0 0 1 {ox + x:.3f} {oy + y:.3f} 0"
            build_items.append(f'  <item objectid="{number}" transform="{at}"/>\n')
            cfg = plate.model_settings_xml(label, test_plate.OVERRIDES)
            block = cfg[cfg.index("  <object "):cfg.index("</config>")]
            settings.append(block.replace('<object id="1">', f'<object id="{number}">').replace('<part id="1"', f'<part id="{number}"'))
            instances[-1].append(number)
            names[-1].append(label)
    head = plate.model_xml(next(iter(meshes.values())), "rack batch", "")
    model = head[:head.index("  <object ")] + "".join(objects) + " </resources>\n <build>\n" + "".join(build_items) + " </build>\n</model>\n"
    plate_xml = ""
    for plate_index, ids in enumerate(instances, 1):
        refs = "".join(
            f'    <model_instance>\n      <metadata key="object_id" value="{i}"/>\n      <metadata key="instance_id" value="0"/>\n'
            f'      <metadata key="identify_id" value="{i}"/>\n    </model_instance>\n' for i in ids)
        plate_xml += (f'  <plate>\n    <metadata key="plater_id" value="{plate_index}"/>\n    <metadata key="plater_name" value=""/>\n'
                      f'    <metadata key="locked" value="false"/>\n{refs}  </plate>\n')
    config = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "".join(settings) + plate_xml + "</config>\n"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", plate.CONTENT_TYPES)
        z.writestr("_rels/.rels", plate.RELS)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/project_settings.config", json.dumps(plate.build_project_settings(profiles, test_plate.OVERRIDES), indent=4))
        z.writestr("Metadata/model_settings.config", config)
    for i, (n, p) in enumerate(zip(names, plates), 1):
        log.info("plate %d: %d parts, %s", i, len(n), ", ".join(n))
    if preview:
        draw(plates, items, meshes, preview)
    return names


def draw(plates: list[list[tuple[int, float, float]]], items: list[str], meshes: dict[str, trimesh.Trimesh], path: Path) -> None:
    """One picture of every plate: part outlines on the bed, with the 10 mm brim."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    fig, axes = plt.subplots(1, len(plates), figsize=(4.2 * len(plates), 4.6), squeeze=False)
    for ax, (k, placed) in zip(axes[0], enumerate(plates, 1)):
        ax.add_patch(Rectangle((0, 0), BED, BED, fill=False, lw=2))
        for item, x, y in placed:
            name = items[item]
            w, d = meshes[name].extents[:2]
            ax.add_patch(Rectangle((x - w / 2 - BRIM, y - d / 2 - BRIM), w + 2 * BRIM, d + 2 * BRIM, fc="#fde4c4", ec="none"))
            ax.add_patch(Rectangle((x - w / 2, y - d / 2), w, d, fc="#4c78a8", ec="k"))
            ax.text(x, y, name.replace(" ", "\n"), ha="center", va="center", fontsize=7, color="w")
        ax.set_xlim(-5, BED + 5)
        ax.set_ylim(-5, BED + 5)
        ax.set_aspect("equal")
        ax.set_title(f"Plate {k}: {len(placed)} parts, "
                     f"{sum(meshes[items[i]].volume for i, _, _ in placed) / 1000:.0f} cm3", fontsize=9)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(path, dpi=110)


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", type=Path, default=plate.APP_PROFILES, help="Snapmaker profile folder")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--preview", type=Path, help="write a picture of the plates")
    ap.add_argument("--have", type=int, default=1, help="of each part already printed (default 1: the test plate)")
    ap.add_argument("--count", action="append", default=[], metavar="PART=N",
                    help='print exactly N of a part, e.g. --count "foot plug=4" (repeatable)')
    ap.add_argument("--max-cm3", type=float, default=MAX_CM3, help="part volume per plate")
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    set_counts = {}
    for spec in args.count:
        name, _, n = spec.rpartition("=")
        if name not in STL:
            ap.error(f"--count: unknown part {name!r}; one of {', '.join(STL)}")
        set_counts[name] = int(n)
    build(args.out, args.profiles, args.have, args.max_cm3, args.preview, set_counts)


if __name__ == "__main__":
    main()

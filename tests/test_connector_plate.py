"""The first connector test plate: one of each printed part, M3 holes in, ready for the U1."""
import json
import re
import zipfile
from pathlib import Path

import pytest
import trimesh

from tools import make_connector_plate as plate
from tools import make_test_print

# Building the 3mf reads the U1 profiles from the installed Snapmaker Orca app, which CI does not have
needs_orca = pytest.mark.skipif(not make_test_print.APP_PROFILES.is_dir(), reason="Snapmaker Orca is not installed")

ROOT = Path(__file__).resolve().parent.parent
BED = (0.5, 1.0, 270.5, 271.0)  # printable area of the Snapmaker U1, from its Orca profile
BRIM = 5.0


@pytest.fixture(scope="module")
def parts() -> list[tuple[str, trimesh.Trimesh, tuple[float, float]]]:
    return plate.plate_parts()


def test_one_of_each_part_is_on_the_plate(parts) -> None:
    assert [name for name, _, _ in parts] == ["3-way", "4-way_tee", "5-way", "tee", "elbow", "sliding_clamp", "foot_plug"]
    assert all(mesh.is_watertight for _, mesh, _ in parts)


def test_every_part_sits_on_the_bed_inside_the_printable_area_with_room_for_its_brim(parts) -> None:
    boxes = []
    for name, mesh, (x, y) in parts:
        assert mesh.bounds[0][2] == pytest.approx(0, abs=1e-6), name
        half_x, half_y = mesh.extents[0] / 2 + BRIM, mesh.extents[1] / 2 + BRIM
        box = (x - half_x, y - half_y, x + half_x, y + half_y)
        assert box[0] >= BED[0] and box[1] >= BED[1] and box[2] <= BED[2] and box[3] <= BED[3], name
        boxes.append((name, box))
    for i, (a, p) in enumerate(boxes):
        for b, q in boxes[i + 1:]:
            apart = p[2] <= q[0] or q[2] <= p[0] or p[3] <= q[1] or q[3] <= p[1]
            assert apart, f"{a} and {b} overlap"


def test_the_foot_plug_is_printed_collar_down(parts) -> None:
    mesh = {n: m for n, m, _ in parts}["foot_plug"]
    low = mesh.vertices[mesh.vertices[:, 2] < 0.5]
    assert (low[:, :2] ** 2).sum(axis=1).max() ** 0.5 == pytest.approx(13.0, abs=0.2)  # the 26 mm collar is on the bed


def test_the_connectors_keep_their_m3_holes(parts) -> None:
    for name, mesh, _ in parts:
        source = {"3-way": "emt_3_way", "4-way_tee": "emt_4_way_tee", "5-way": "emt_5_way", "tee": "emt_tee", "elbow": "emt_elbow",
                  "sliding_clamp": "emt_sliding_clamp"}.get(name)
        if source:
            original = trimesh.load_mesh(ROOT / "models" / "connectors" / f"{source}_m3.stl")
            assert mesh.volume == pytest.approx(original.volume, rel=1e-6), name  # moved onto the bed, not altered


@needs_orca
def test_the_3mf_has_no_supports_and_the_brim_that_held(tmp_path: Path) -> None:
    out = tmp_path / "plate.3mf"
    plate.build(out)
    with zipfile.ZipFile(out) as z:
        model = z.read("3D/3dmodel.model").decode()
        objects = z.read("Metadata/model_settings.config").decode()
        project = json.loads(z.read("Metadata/project_settings.config"))
    assert len(re.findall(r"<object id=", model)) == 7
    assert objects.count('key="enable_support" value="0"') == 7
    assert objects.count('key="brim_object_gap" value="0"') == 7 and objects.count('key="brim_width" value="10"') == 7
    assert project["brim_use_efc_outline"] == "1" and project["enable_support"] == "0"
    assert project["filament_settings_id"][0].startswith("Generic ASA")


@needs_orca
def test_connectors_can_be_printed_with_fewer_walls_and_the_plug_keeps_six(tmp_path: Path) -> None:
    out = tmp_path / "plate.3mf"
    plate.build(out, connector_walls=4)
    with zipfile.ZipFile(out) as z:
        objects = z.read("Metadata/model_settings.config").decode()
    walls = {}
    for block in objects.split("<object ")[1:]:
        name, loops = re.search(r'key="name" value="([^"]+)"', block), re.search(r'key="wall_loops" value="(\d+)"', block)
        assert name and loops
        walls[name.group(1)] = loops.group(1)
    assert walls["foot_plug"] == "6" and {v for k, v in walls.items() if k != "foot_plug"} == {"4"}

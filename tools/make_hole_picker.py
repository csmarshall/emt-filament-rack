"""A self-contained page for choosing where the set screw holes go, on 3D models of each part with no holes.

Modified from matttheamateur's 1/2" EMT connectors, CC BY-SA 4.0 (see third_party/).

Usage: uv run python -m tools.make_hole_picker [--out FILE]
"""
import argparse
import base64
import json
import logging
from pathlib import Path

import numpy as np
import trimesh

from rack import connectors
from rack import log as rack_log
from tools import make_bore_coupon as coupon
from tools import make_clamp as clamp
from tools import make_connectors as mc

log = logging.getLogger("hole_picker")

OUT = Path(__file__).resolve().parent.parent / "models" / "hole_picker.html"
PARTS = (*connectors.FILES, "sliding clamp")
HOLE_DEPTH = 13.0  # mm from the socket mouth to the screw, the same on every part
MIN_WALL, MAX_WALL = 1.5, 8.0  # a spot outside this is a neighbouring arm or a thin edge, not a screw wall


def source_file(name: str) -> str:
    """The author's STL a part is made from."""
    return clamp.SOURCE if name == "sliding clamp" else connectors.FILES[name]


def openings_of(name: str) -> list[connectors.Socket]:
    """Every socket a screw can go into; the clamp's through bore counts as one from each end."""
    if name != "sliding clamp":
        return list(connectors.kind_sockets(name))
    source = connectors.load(clamp.SOURCE)
    low, high = source.bounds[0][0], source.bounds[1][0]
    ends = [connectors.Socket((side, 0, 0), 18.3, (high - low) / 2 + 1, (float(face), 13.0, 13.0))
            for side, face in ((-1, low), (1, high))]
    return [connectors.sockets(source)[0], *ends]


def blank(name: str) -> tuple[trimesh.Trimesh, list[connectors.Socket]]:
    """The part with its bores opened and every set screw hole filled, plus its openings."""
    source = connectors.load(source_file(name))
    openings = openings_of(name)
    cap, _, _ = coupon.source()
    plugs, bores = [], []
    for index, opening in enumerate(openings):
        for axis, out in mc.set_screw_holes(source, opening):
            wall = mc.wall_end(source, axis, out)
            plugs.append(mc.cylinder(mc.STOCK_HOLE + 0.3, axis + out * (opening.bore / 2 - 0.1), axis + out * wall))
        if name == "sliding clamp" and index > 0:
            through = coupon.cutter(cap, opening.depth, clamp.THROUGH_BORE)
            through.apply_translation([0, 0, -cap.bounds[1][2]])
            through.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], opening.direction))
            through.apply_translation(opening.axis_point)
            bores.append(through)
        else:
            bores.append(mc.bore_cutter(cap, opening))
    filled = trimesh.boolean.union([mc.repaired(name, source), *plugs], engine="manifold")
    return trimesh.boolean.difference([filled, *bores], engine="manifold"), openings


def candidates(mesh: trimesh.Trimesh, openings: list[connectors.Socket]) -> list[dict]:
    """Each place a screw can go: one per socket and side whose wall is a single clear thickness."""
    found = []
    for index, opening in enumerate(openings):
        inward = -np.array(opening.direction, dtype=float)
        axis = np.array(opening.axis_point) + inward * HOLE_DEPTH
        for i in (i for i in range(3) if inward[i] == 0):
            for sign in (1, -1):
                out = np.eye(3)[i] * sign
                start = axis + out * (opening.bore / 2 + 0.3)
                hits = mesh.ray.intersects_location([start], [out])[0]
                distances = sorted({round(float(np.linalg.norm(h - start)), 3) for h in hits})
                if len(distances) != 1:
                    continue
                wall = distances[0] + 0.3
                if not MIN_WALL <= wall <= MAX_WALL:
                    continue
                point = axis + out * (opening.bore / 2 + wall)
                found.append({"socket": index, "out": [int(v) for v in out], "point": [round(float(v), 2) for v in point]})
    return found


def part_data(name: str) -> dict:
    """Everything the page needs for one part."""
    mesh, openings = blank(name)
    source = connectors.load(source_file(name))
    author = [[index, [int(v) for v in out]] for index, opening in enumerate(openings) for _, out in mc.set_screw_holes(source, opening)]
    spots = candidates(mesh, openings)
    log.info("%s: %d places for a screw, the author used %d", name, len(spots), len(author))
    triangles = np.asarray(mesh.triangles, dtype=np.float32)
    return {"name": name, "positions": base64.b64encode(triangles.tobytes()).decode(), "candidates": spots, "author": author}


PAGE = """<!doctype html>
<meta charset="utf-8">
<title>Set screw hole picker</title>
<style>
body{margin:0;font:14px system-ui;background:#1c1f24;color:#eee;display:flex;flex-direction:column;height:100vh}
header{display:flex;flex-wrap:wrap;gap:8px;padding:10px;align-items:center}
button{font:inherit;padding:6px 12px;border:1px solid #555;border-radius:6px;background:#2b3038;color:#eee;cursor:pointer}
button.on{background:#3b82f6;border-color:#3b82f6}
#view{flex:1;min-height:0}
p{margin:0;padding:0 10px 8px;color:#aab}
#out{display:none;margin:8px;height:120px}
</style>
<header><span id="tabs"></span><button id="author">Show original holes</button><button id="clear">Clear this part</button><button id="save">Export picks</button></header>
<p>Drag to rotate, scroll to zoom. Click a faint dot, or the wall near it, to add or remove a screw. Grid = print bed. <b style="color:#fb923c">Orange</b> = top face as printed, where the last holes failed. <span id="count"></span></p>
<div id="view"></div>
<textarea id="out" readonly></textarea>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const PARTS = __DATA__;
const KEY = 'emt-hole-picks';
const picks = JSON.parse(localStorage.getItem(KEY) || '{}');
const view = document.getElementById('view');
const renderer = new THREE.WebGLRenderer({antialias:true});
view.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.add(new THREE.HemisphereLight(0xffffff, 0x333344, 2.2));
const sun = new THREE.DirectionalLight(0xffffff, 1.2); sun.position.set(1, -2, 3); scene.add(sun);
const camera = new THREE.PerspectiveCamera(35, 1, 1, 2000); camera.up.set(0, 0, 1);
const controls = new OrbitControls(camera, renderer.domElement);
let group, mesh, part, showAuthor = false;
const id = c => c.socket + ':' + c.out.join(',');
const chosen = () => picks[part.name] ||= [];

function disc(c, radius, colour, opacity) {
  const m = new THREE.Mesh(new THREE.CircleGeometry(radius, 32),
    new THREE.MeshBasicMaterial({color:colour, transparent:true, opacity, side:THREE.DoubleSide, depthWrite:false}));
  const n = new THREE.Vector3(...c.out);
  m.position.set(...c.point).addScaledVector(n, 0.15);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), n);
  return m;
}

function draw() {
  group.children.filter(o => o.userData.marker).forEach(o => group.remove(o));
  for (const c of part.candidates) {
    const on = chosen().includes(id(c)), top = c.out[2] === 1;
    const d = disc(c, on ? 2.4 : 1.4, top ? 0xfb923c : on ? 0x22c55e : 0xffffff, on ? 1 : 0.4);
    d.userData.marker = true; group.add(d);
    if (showAuthor && part.author.some(([s, o]) => s + ':' + o.join(',') === id(c))) {
      const ring = new THREE.Mesh(new THREE.RingGeometry(3, 3.6, 32), new THREE.MeshBasicMaterial({color:0x38bdf8, side:THREE.DoubleSide}));
      ring.position.copy(d.position); ring.quaternion.copy(d.quaternion); ring.userData.marker = true; group.add(ring);
    }
  }
  const total = Object.values(picks).reduce((n, l) => n + l.length, 0);
  document.getElementById('count').textContent = chosen().length + ' on this part, ' + total + ' in all.';
  localStorage.setItem(KEY, JSON.stringify(picks));
}

function show(p) {
  part = p;
  if (group) scene.remove(group);
  group = new THREE.Group(); scene.add(group);
  const bytes = Uint8Array.from(atob(p.positions), c => c.charCodeAt(0));
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bytes.buffer), 3));
  g.computeVertexNormals(); g.computeBoundingBox();
  mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({color:0x8b93a1, roughness:0.7}));
  group.add(mesh);
  group.add(new THREE.LineSegments(new THREE.EdgesGeometry(g, 25), new THREE.LineBasicMaterial({color:0x222831})));
  const box = g.boundingBox, centre = box.getCenter(new THREE.Vector3());
  const grid = new THREE.GridHelper(150, 15, 0x555555, 0x333333);
  grid.rotation.x = Math.PI / 2; grid.position.set(centre.x, centre.y, box.min.z - 0.05); group.add(grid);
  controls.target.copy(centre);
  camera.position.set(centre.x + 130, centre.y - 150, centre.z + 110);
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('on', b.textContent === p.name));
  draw();
}

const ray = new THREE.Raycaster();
let down;
renderer.domElement.addEventListener('pointerdown', e => down = [e.clientX, e.clientY]);
renderer.domElement.addEventListener('pointerup', e => {
  if (Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;
  const r = renderer.domElement.getBoundingClientRect();
  ray.setFromCamera(new THREE.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera);
  const hit = ray.intersectObject(mesh)[0];
  if (!hit) return;
  const near = part.candidates
    .filter(c => new THREE.Vector3(...c.out).dot(hit.face.normal) > 0.7)
    .map(c => [hit.point.distanceTo(new THREE.Vector3(...c.point)), c])
    .sort((a, b) => a[0] - b[0])[0];
  if (!near || near[0] > 16) return;
  const list = chosen(), k = list.indexOf(id(near[1]));
  k < 0 ? list.push(id(near[1])) : list.splice(k, 1);
  draw();
});

for (const p of PARTS) {
  const b = document.createElement('button'); b.textContent = p.name; b.onclick = () => show(p);
  document.getElementById('tabs').append(b, ' ');
}
document.getElementById('author').onclick = e => { showAuthor = !showAuthor; e.target.classList.toggle('on', showAuthor); draw(); };
document.getElementById('clear').onclick = () => { picks[part.name] = []; draw(); };
document.getElementById('save').onclick = () => {
  const text = JSON.stringify(picks, null, 1);
  const out = document.getElementById('out'); out.style.display = 'block'; out.value = text;
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], {type:'application/json'}));
  a.download = 'hole_picks.json'; a.click();
};
new ResizeObserver(() => {
  renderer.setSize(view.clientWidth, view.clientHeight);
  camera.aspect = view.clientWidth / view.clientHeight; camera.updateProjectionMatrix();
}).observe(view);
renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
show(PARTS[0]);
</script>
"""


def build(out: Path) -> None:
    """Write the picker page."""
    data = json.dumps([part_data(name) for name in PARTS])
    out.write_text(PAGE.replace("__DATA__", data))


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    build(args.out)
    log.info("wrote %s", args.out)


if __name__ == "__main__":
    main()

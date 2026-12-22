// The page: reads the inputs, asks rack/web.py (run by Pyodide) for the answer and draws it. No rack rules live here.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { STLLoader } from "three/addons/loaders/STLLoader.js";

const $ = (id) => document.getElementById(id);
const INCH = 25.4, CUBE_IN = 26 / INCH, ROD_MM = 17.93;
const SOURCES = ["__init__", "log", "model", "place", "report", "web"];
// Cut lengths of the repository's own rack, kept exact so the first drawing matches its cut sheet.
const DEFAULTS = { long: 18 - CUBE_IN, level_height: 12 - CUBE_IN, depth: 6, half_depth: (6 + CUBE_IN) / 2 - CUBE_IN };
const BLOCK_OPACITY = 0.2; // the ballast block's fill: faint enough that the bars and clamps under it show
const BLOCK_DEFAULTS ={ block_length: 15.625, block_width: 7.625, block_height: 7.625 }; // inches, a nominal 8 x 8 x 16 block
const SPOOL_DEFAULTS = { big: 200, little: 160, bigw: 70, littlew: 55 }; // mm, exact so the default link stays empty
// The colour of each printed part in the 3D view; the parts table shows the same colour beside its name.
const COLOURS = { "3-way": 0x35d06a, "4-way tee": 0xff8a2b, "5-way": 0x3d8bff, tee: 0xb85cff, elbow: 0xff4d5e,
  "sliding clamp": 0xffd21f, "foot plug": 0x555a66 };
const css = (kind) => `#${COLOURS[kind].toString(16).padStart(6, "0")}`;

let web, report, table, sheet = "", shownBays = 2;
let levels = [0, 1, 2, 3].map(() => ({ kind: "full", bays: null }));

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  Object.assign(node, attrs);
  return node;
}

// Every typed length is shown in the chosen unit; the rules get inches, the drawing millimetres.
const LENGTHS = ["block_length", "block_width", "block_height", "stick", "long", "level_height", "half_level_height", "depth", "half_depth", "kerf", "big", "little", "bigw", "littlew"];
const perInch = (unit = $("units").value) => (unit === "cm" ? 2.54 : 1);
const field = (inches, id = "") => (inches * perInch()).toFixed(id === "kerf" ? 3 : 2);
const show = (mm) => ($("units").value === "cm" ? `${(mm / 10).toFixed(1)} cm` : report.inch_text(mm)); // inches as fractions, like the cut sheet
// "level post (full and half)": one field for both, or a separate row for half levels (identical to start with).
const SPLIT_TIP = "Click to give full and half levels separate post heights";
const JOIN_TIP = "Click to use one post height for full and half levels (keeps the longer of the two)";
const posts = {
  split: () => !$("half_post_row").hidden,
  show(split) {
    $("half_post_row").hidden = !split;
    $("split_post").textContent = split ? "full" : "full and half";
    $("split_post").title = split ? JOIN_TIP : SPLIT_TIP;
    $("join_post").title = JOIN_TIP;
  },
  toggle() {
    const split = !posts.split();
    if (split) {
      setInches("half_level_height", inches("level_height"));
    } else {
      const longer = Math.max(inches("level_height") ?? 0, inches("half_level_height") ?? 0);
      if (longer > 0) setInches("level_height", longer);
      $("half_level_height").dataset.in = "";
    }
    posts.show(split);
    update();
  },
};

// Everything a user can tweak, in the form rack/web.py reads and writes for the link.
function pageState() {
  const mm = (id) => (inches(id) === null ? null : inches(id) * INCH);
  return { unit: $("units").value, ...Object.fromEntries(Object.keys(DEFAULTS).map((id) => [id, inches(id)])), bays: typed("bays"),
    half_level_height: posts.split() ? inches("half_level_height") : null,
    raised: $("raised").checked, tube_cutter: $("tube_cutter").checked, kerf: inches("kerf"), stick: inches("stick"),
    emt_kg_per_m: typed("emt_weight"), fill_percent: typed("fill"),
    ballast: $("ballast").checked, block_length: inches("block_length"), block_width: inches("block_width"), block_height: inches("block_height"),
    block_kg: typed("block_kg"), spool_kg: [typed("kg_big"), typed("kg_little")],
    spools: [mm("big"), mm("little")], spool_widths: [mm("bigw"), mm("littlew")], levels };
}

function applyState(state) {
  $("units").value = state.unit;
  for (const node of document.querySelectorAll(".u")) node.textContent = state.unit;
  for (const id of Object.keys(DEFAULTS)) setInches(id, state[id]);
  posts.show(state.half_level_height !== null);
  if (state.half_level_height !== null) setInches("half_level_height", state.half_level_height);
  $("emt_weight").value = state.emt_kg_per_m;
  $("fill").value = state.fill_percent;
  $("ballast").checked = state.ballast;
  for (const id of Object.keys(BLOCK_DEFAULTS)) setInches(id, state[id]);
  $("block_kg").value = state.block_kg;
  $("kg_big").value = state.spool_kg[0];
  $("kg_little").value = state.spool_kg[1];
  setInches("kerf", state.kerf);
  setInches("stick", state.stick);
  ["big", "little"].forEach((id, i) => setInches(id, state.spools[i] / INCH));
  ["bigw", "littlew"].forEach((id, i) => setInches(id, state.spool_widths[i] / INCH));
  $("bays").value = state.bays;
  shownBays = state.bays;
  $("raised").checked = state.raised;
  $("tube_cutter").checked = state.tube_cutter;
  levels = state.levels;
}

function updateLink() {
  const state = pageState();
  const { half_level_height: half, ...rest } = state;
  if (Object.values(rest).some((v) => v === null || (Array.isArray(v) && v.includes(null))) || (posts.split() && half === null)) return; // mid-edit
  const link = web.encode_state(JSON.stringify(state));
  const query = link ? `#${link}` : "";
  history.replaceState(null, "", `${location.pathname}${location.search}${query}`);
  $("share").href = `${location.origin}${location.pathname}${location.search}${query}`;
}

// Each length field keeps its exact value in inches beside what it shows, so changing units never drifts.
const inches = (id) => ($(id).dataset.in === "" ? null : Number($(id).dataset.in));
function remember(id) {
  $(id).dataset.in = typed(id) === null ? "" : String(typed(id) / perInch());
}

function setInches(id, value) {
  $(id).dataset.in = String(value);
  $(id).value = field(value, id);
}

function changeUnits() {
  for (const id of LENGTHS) {
    if (inches(id) !== null) $(id).value = field(inches(id), id);
  }
  for (const node of document.querySelectorAll(".u")) node.textContent = $("units").value;
  update();
}

const typed = (id) => ($(id).value === "" ? null : Number($(id).value));


// Full levels below the top always run every bay.
function tidyLevels() {
  levels.forEach((level, i) => { if (level.kind === "full" && i < levels.length - 1) level.bays = null; });
}

function drawEditor() {
  const rows = levels.map((level, i) => {
    const row = el("div", undefined, { className: "level" });
    row.append(el("b", `${i + 1} ${level.kind}`));
    const editable = level.kind === "half" || i === levels.length - 1;
    for (let b = 0; b < shownBays; b++) {
      const on = !level.bays || level.bays[b];
      const button = el("button", "", { type: "button", className: on ? "bay on" : "bay", disabled: !editable, title: `bay ${b + 1}` });
      button.onclick = () => {
        const bays = level.bays || Array(shownBays).fill(true);
        bays[b] = !bays[b];
        level.bays = bays;
        update();
      };
      row.append(button);
    }
    const remove = el("button", "×", { type: "button", title: "remove level" });
    remove.onclick = () => { levels.splice(i, 1); update(); };
    row.append(remove);
    return row;
  });
  $("levels").replaceChildren(...rows.reverse());
}

function fillTable(id, header, rows) {
  const line = (cells, tag) => { const tr = el("tr"); tr.append(...cells.map((c) => (c instanceof Node ? c : el(tag, c)))); return tr; };
  $(id).replaceChildren(line(header, "th"), ...rows.map((r) => line(r, "td")));
}

function swatch(kind) {
  const cell = el("td");
  cell.append(el("span", "", { className: "swatch", title: `${kind}: this colour in the 3D view` }));
  cell.firstChild.style.background = css(kind);
  return cell;
}

function stlLink(kind) {
  const cell = el("td");
  cell.append(el("a", "STL", { href: table[kind].stl, download: "" }));
  return cell;
}

function spoolSvg(spool) {
  const { shelf, diameter, rail_spacing: apart, pitch, fit } = spool;
  const r = ROD_MM / 2, width = 300, height = pitch + 120;
  const circle = (x, y, radius, fill, stroke) => `<circle cx="${x}" cy="${y}" r="${radius}" fill="${fill}" stroke="${stroke}" stroke-width="2"/>`;
  const rails = (y) => [-apart / 2, apart / 2].map((x) => circle(x, y, r, "#9aa1a8", "#444")).join("");
  const spoolShape = fit ? circle(0, -fit.above_rail_centres, diameter / 2, fit.room < 0 ? "#c0182b55" : "#2b6fc433", "#2b6fc4")
    + circle(0, -fit.above_rail_centres, 26, "none", "#2b6fc4") : "";
  const note = fit ? `${show(fit.top)} above rail centres, ${show(fit.room)} to spare` : "falls between the rails";
  const figure = el("figure");
  figure.innerHTML = `<figcaption></figcaption><svg width="210" height="${height * 0.7}" viewBox="${-width / 2} ${-pitch - 40} ${width} ${height}">
    <line x1="${-width / 2}" x2="${width / 2}" y1="${-pitch}" y2="${-pitch}" stroke="#bbb" stroke-dasharray="6"/>
    ${rails(-pitch)}${rails(0)}${spoolShape}</svg>`;
  figure.querySelector("figcaption").textContent = `${shelf} shelf, ${show(diameter)} spool: ${note}`;
  return figure;
}

// 3D view, z up.
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(30, 1, 10, 100000);
camera.up.set(0, 0, 1);
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
$("view").append(renderer.domElement);
const controls = new OrbitControls(camera, renderer.domElement);
const rack = new THREE.Group();
const sun = new THREE.DirectionalLight(0xffffff, 1.6);
sun.position.set(-1, -2, 3);
scene.add(rack, sun, new THREE.HemisphereLight(0xffffff, 0x666666, 1.4));
const stls = new Map();
let framed = "";

// The width ruler's numbers lie along the line running back from their tick to the rack, as that line looks on screen
// from here: the near ones on the far side of the tick from the rack, the others on the rack's side of it.
function alignWidthLabels() {
  camera.updateMatrixWorld();
  widthRuler.updateMatrixWorld();
  const { clientWidth: w, clientHeight: h } = renderer.domElement;
  for (const sprite of widthRuler.children) {
    if (sprite.userData.near === undefined) continue;
    const tick = sprite.getWorldPosition(new THREE.Vector3()), back = tick.clone().add(new THREE.Vector3(0, 100, 0));
    tick.project(camera);
    back.project(camera);
    let dx = (back.x - tick.x) * w, dy = (back.y - tick.y) * h;
    const flipped = dx < 0; // keep the text reading left to right
    if (flipped) [dx, dy] = [-dx, -dy];
    const endsAtTick = sprite.userData.near !== flipped;
    sprite.material.rotation = Math.atan2(dy, dx);
    sprite.center.x = 0.5 + (endsAtTick ? 1 : -1) * sprite.userData.reach / 256; // 256 is the label canvas's width
  }
}

function render() {
  alignWidthLabels();
  renderer.render(scene, camera);
}
controls.addEventListener("change", render);
new ResizeObserver(() => {
  const { clientWidth: w, clientHeight: h } = $("view");
  renderer.setSize(w, h);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  render();
}).observe($("view"));

// A faint square post on the floor to the right of the rack, in line with its back wall: both scales on its front face.
const ruler = new THREE.Group();
scene.add(ruler);
const SIDE = 26; // mm, the same cross-section as a connector

// A number as a sprite facing the camera, centred on (x, y, z).
function label(text, x, y, z) {
  const canvas = document.createElement("canvas");
  Object.assign(canvas, { width: 256, height: 64 });
  const pen = canvas.getContext("2d");
  Object.assign(pen, { font: "44px system-ui", fillStyle: "#334", textAlign: "center", textBaseline: "middle" });
  pen.fillText(text, 128, 32);
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(canvas), transparent: true, opacity: 0.85 }));
  sprite.userData.reach = pen.measureText(text).width / 2 + 20; // from its middle to just past either end, in canvas pixels
  sprite.position.set(x, y, z);
  sprite.scale.set(125, 31, 1);
  return sprite;
}

// Both rulers stop at the first numbered mark of the design's units at or past what they measure: whole feet, or half metres.
function rulerLength(extent) {
  const step = $("units").value === "cm" ? 500 : 12 * INCH;
  return Math.ceil(extent / step - 1e-6) * step;
}

// A size rounded up to a whole inch (or centimetre), with "~" when that changed it, and the same in feet and inches (or metres).
function sizeText(mm) {
  const metric = $("units").value === "cm", unit = metric ? 10 : INCH;
  const exact = mm / unit, whole = Math.ceil(exact - 0.005); // a size that shows as whole is not rounded up again
  const about = Math.abs(whole - exact) < 0.005 ? "" : "~";
  if (metric) return [`${whole} cm${about}`, ` (${(whole / 100).toFixed(2)} m)`];
  return [`${whole}"${about}`, ` (${Math.floor(whole / 12)}' ${whole % 12}")`];
}

// A measured size, larger and fainter than the ruler's numbers and drawn over whatever is behind it, its second part at
// three quarters of the size. `left` puts the text's left end on the point instead of its middle; `up` is how far up the
// text's canvas the point sits.
function sizeLabel(mm, x, y, z, left, up) {
  const [main, after] = sizeText(mm);
  const canvas = document.createElement("canvas");
  Object.assign(canvas, { width: 512, height: 64 });
  const pen = canvas.getContext("2d");
  Object.assign(pen, { fillStyle: "#334", textBaseline: "alphabetic" });
  const fonts = ["44px system-ui", "33px system-ui"];
  const widths = [main, after].map((text, i) => { pen.font = fonts[i]; return pen.measureText(text).width; });
  let at = (512 - widths[0] - widths[1]) / 2;
  [main, after].forEach((text, i) => { pen.font = fonts[i]; pen.fillText(text, at, 47); at += widths[i]; });
  const figure = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(canvas), transparent: true, opacity: 0.5, depthTest: false }));
  figure.renderOrder = 1;
  figure.center.set(left ? (512 - widths[0] - widths[1]) / 2 / 512 : 0.5, up);
  figure.position.set(x, y, z);
  figure.scale.set(250 * 1.5, 31 * 1.5, 1);
  return figure;
}

function dashed(from, to) {
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(...from), new THREE.Vector3(...to)]),
    new THREE.LineDashedMaterial({ color: 0x223344, dashSize: 18, gapSize: 12 }));
  line.computeLineDistances();
  return line;
}

function drawRuler(left, height, from, rackRight) {
  ruler.clear();
  // from over the rack to the ruler's far edge, at the top of what the rack holds
  ruler.add(dashed([from, -SIDE / 2, height], [left + WIDTH_DEEP / 2, -SIDE / 2, height]));
  ruler.add(sizeLabel(height, (rackRight + left) / 2, -SIDE / 2, height, false, 0.1)); // sitting on that line
  const tall = rulerLength(height);
  const post = new THREE.Mesh(new THREE.BoxGeometry(WIDTH_DEEP, SIDE, tall),
    new THREE.MeshBasicMaterial({ color: 0xdde1e6, transparent: true, opacity: 0.25, depthWrite: false }));
  post.position.set(left, 0, tall / 2);
  const ticks = [];
  // The design's units go on the left edge, the other scale on the right; the middle edge stays blank.
  const metric = $("units").value === "cm";
  const mark = (z, fraction, text, onLeft) => {
    const side = onLeft ? -1 : 1, edge = left + side * WIDTH_DEEP / 2;
    ticks.push(edge, -SIDE / 2, z, edge - side * WIDTH_TICK * (fraction / 0.6), -SIDE / 2, z);
    if (text) ruler.add(label(text, edge + side * 55, -SIDE / 2, z));
  };
  for (let i = 0; i * INCH <= tall + 0.01; i++) {
    mark(i * INCH, i % 12 === 0 ? 0.6 : i % 6 === 0 ? 0.4 : 0.2, i && i % 12 === 0 ? `${i / 12} ft` : "", !metric);
  }
  for (let cm = 5; cm * 10 <= tall + 0.01; cm += 5) {
    mark(cm * 10, cm % 50 === 0 ? 0.6 : cm % 10 === 0 ? 0.4 : 0.2, cm % 50 === 0 ? `${cm} cm` : "", metric);
  }
  const lines = new THREE.BufferGeometry();
  lines.setAttribute("position", new THREE.Float32BufferAttribute(ticks, 3));
  ruler.add(post, new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ color: 0x223344, transparent: true, opacity: 0.85 })));
}

// A second post lying on the floor in front of the rack, zero at its left side: the same scales on its front face, for width.
const widthRuler = new THREE.Group();
scene.add(widthRuler);
const FRONT_GAP = 230; // mm from the front of the rack to the width ruler, so both rows of numbers show clear of it

const WIDTH_DEEP = 32; // mm front to back of the width ruler, which lies flat on the ground
const WIDTH_FIGURE = 220; // mm in front of the ruler for the written width
const WIDTH_TICK = 0.4 * WIDTH_DEEP; // the longest tick: two facing ones leave a fifth of the width clear between them

function drawWidthRuler(from, width, depth) {
  widthRuler.clear();
  const long = rulerLength(width);
  // The vertical ruler's faint body as a flat strip, with its edge drawn.
  const shape = new THREE.PlaneGeometry(long, WIDTH_DEEP);
  const strip = new THREE.Mesh(shape, new THREE.MeshBasicMaterial({ color: 0xdde1e6, transparent: true, opacity: 0.25, depthWrite: false }));
  const outline = new THREE.LineSegments(new THREE.EdgesGeometry(shape), new THREE.LineBasicMaterial({ color: 0xbcc2cc }));
  strip.position.set(from + long / 2, 0, 0);
  outline.position.copy(strip.position);
  const front = -WIDTH_DEEP / 2, top = 0.5;
  const ticks = [];
  // The design's units from the near edge, the other scale from the far one. alignWidthLabels sets each number beside its tick.
  const metric = $("units").value === "cm";
  const mark = (along, fraction, text, near) => {
    const side = near ? -1 : 1, edge = side * WIDTH_DEEP / 2;
    ticks.push(from + along, edge, top, from + along, edge - side * WIDTH_TICK * (fraction / 0.6), top);
    if (!text) return;
    const number = label(text, from + along, edge, top);
    number.userData.near = near;
    widthRuler.add(number);
  };
  for (let i = 0; i * INCH <= long + 0.01; i++) {
    mark(i * INCH, i % 12 === 0 ? 0.6 : i % 6 === 0 ? 0.4 : 0.2, i && i % 12 === 0 ? `${i / 12} ft` : "", !metric);
  }
  for (let cm = 5; cm * 10 <= long + 0.01; cm += 5) {
    mark(cm * 10, cm % 50 === 0 ? 0.6 : cm % 10 === 0 ? 0.4 : 0.2, cm % 50 === 0 ? `${cm} cm` : "", metric);
  }
  const lines = new THREE.BufferGeometry();
  lines.setAttribute("position", new THREE.Float32BufferAttribute(ticks, 3));
  // Dashed from the back of the rack's left and right extremes out to the ruler, since perspective hides where they line up.
  // The right-hand line runs on past the ruler's numbers, so the width can be written at its end, clear of the rest.
  const beyond = front - WIDTH_FIGURE;
  widthRuler.add(dashed([from, FRONT_GAP + depth, top], [from, front, top]), dashed([from + width, FRONT_GAP + depth, top], [from + width, beyond, top]));
  widthRuler.add(sizeLabel(width, from + width + 20, beyond, top, true, 0.5));
  widthRuler.add(strip, outline, new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ color: 0x223344, transparent: true, opacity: 0.85 })));
}

// The floor under the feet: a light line along the back wall and one along the front, running on to the ruler.
function drawFloor(box) {
  const points = [box.min.y + SIDE / 2, box.max.y - SIDE / 2].flatMap((y) => [
    new THREE.Vector3(box.min.x - 1000, y, 0), new THREE.Vector3(box.max.x + 1300, y, 0)]);
  const line = new THREE.LineBasicMaterial({ color: 0x8a8f98, transparent: true, opacity: 0.55 });
  return new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), line);
}

function geometry(kind) {
  if (!stls.has(kind)) stls.set(kind, new STLLoader().loadAsync(table[kind].stl));
  return stls.get(kind);
}

let drawing = 0;
async function drawRack(reply) {
  const turn = ++drawing;
  const shapes = await Promise.all(reply.meshes.map((m) => geometry(m.kind)));
  if (turn !== drawing) return; // a newer request has taken over
  rack.clear();
  reply.meshes.forEach((m, i) => {
    const mesh = new THREE.Mesh(shapes[i], new THREE.MeshStandardMaterial({ color: COLOURS[m.kind], emissive: COLOURS[m.kind], emissiveIntensity: 0.3, flatShading: true }));
    mesh.matrixAutoUpdate = false;
    mesh.matrix.set(...m.matrix.flat());
    rack.add(mesh);
  });
  const steel = new THREE.MeshStandardMaterial({ color: 0xb8bcc4, metalness: 0.4, roughness: 0.4 });
  for (const pipe of reply.pipes) {
    const a = new THREE.Vector3(...pipe.from), b = new THREE.Vector3(...pipe.to);
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(ROD_MM / 2, ROD_MM / 2, a.distanceTo(b), 20), steel);
    mesh.position.addVectors(a, b).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
    rack.add(mesh);
  }
  const spools = new THREE.Group(); // kept out of the box below, so the ruler and camera follow the rack itself
  for (const spool of reply.placed_spools) {
    const disc = new THREE.CylinderGeometry(spool.diameter / 2, spool.diameter / 2, spool.width * 0.92, 32).rotateZ(Math.PI / 2);
    const mesh = new THREE.Mesh(disc, new THREE.MeshStandardMaterial({ color: spool.shelf === "half" ? 0xf29a9a : 0x8ccaf0,
      transparent: true, opacity: 0.35, depthWrite: false }));
    mesh.position.set(...spool.centre);
    spools.add(mesh);
  }
  // Cinder blocks resting across each bay's two bars: faint, with outlined edges, so the bars and clamps show through.
  // A block that does not fit is still drawn, in red; the shelf is built either way (#52).
  const misfit = reply.ballast.misfits.length > 0;
  for (const block of reply.ballast.blocks) {
    const box = new THREE.BoxGeometry(...block.size);
    const mesh = new THREE.Mesh(box, new THREE.MeshStandardMaterial({ color: misfit ? 0xe05060 : 0x9aa0a6, transparent: true,
      opacity: BLOCK_OPACITY, depthWrite: false }));
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(box), new THREE.LineBasicMaterial({ color: misfit ? 0xc0182b : 0x3a3f47 })));
    mesh.position.set(...block.centre);
    spools.add(mesh);
  }
  rack.updateMatrixWorld(true); // the connectors are placed by matrix, which a bounding box does not apply by itself
  const box = new THREE.Box3().setFromObject(rack), size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
  const all = box.clone().union(new THREE.Box3().setFromObject(spools)); // the rulers also reach over what the rack holds
  rack.add(spools, drawFloor(box));
  drawRuler(box.max.x + 320, all.max.z, box.min.x, all.max.x);
  ruler.position.y = box.max.y - SIDE / 2; // in line with the back wall of the rack
  drawWidthRuler(box.min.x, all.max.x - box.min.x, size.y);
  widthRuler.position.y = box.min.y - FRONT_GAP;
  const reach = rulerLength(all.max.z); // the view takes in the whole of the vertical ruler
  const key = [...size.toArray(), reach].map(Math.round).join();
  if (key !== framed) { // only re-aim when the rack changes size, so a chosen view survives other edits
    framed = key;
    const far = Math.max(size.x, reach) * 2.4;
    centre.z = reach / 2;
    camera.position.set(centre.x + far * 0.45, centre.y - far, centre.z + far * 0.2);
    controls.target.copy(centre);
    controls.update();
  }
  render();
}

function update() {
  tidyLevels();
  $("kerf_row").hidden = $("tube_cutter").checked;
  drawEditor();
  for (const id of [...Object.keys(DEFAULTS), "half_level_height"]) {
    const value = inches(id);
    // Imperial is approximate: the 26 mm cube is 1.024", so a round cut never gives a round centre-to-centre (#53)
    const centres = $("units").value === "cm" ? show((value + CUBE_IN) * INCH) : `~${show((value + CUBE_IN) * INCH)}`;
    $(id).nextElementSibling.textContent = value === null ? "" : `${centres} c-c`;
  }
  const request = { emt_kg_per_m: typed("emt_weight"), fill_percent: typed("fill"), ballast: $("ballast").checked,
    block_length: inches("block_length"), block_width: inches("block_width"), block_height: inches("block_height"),
    block_kg: typed("block_kg"), spool_kg: [typed("kg_big"), typed("kg_little")], half_level_height: posts.split() ? inches("half_level_height") : null, ...Object.fromEntries(Object.keys(DEFAULTS).map((id) => [id, inches(id)])), bays: typed("bays"), levels,
    raised: $("raised").checked, tube_cutter: $("tube_cutter").checked, kerf: inches("kerf"), stick: inches("stick"), spools: ["big", "little"].map((id) => inches(id) && inches(id) * INCH),
    spool_widths: ["bigw", "littlew"].map((id) => inches(id) && inches(id) * INCH), unit: $("units").value };
  const reply = JSON.parse(web.build(JSON.stringify(request), JSON.stringify(table)));
  $("error").textContent = reply.error || "";
  if (reply.error) return; // keep the last good drawing
  $("error").textContent = reply.ballast.misfits.join(" "); // drawn anyway, the block in red
  updateLink();
  sheet = reply.sheet_md;
  // Under a quarter of a stick left over means little margin for a miscut.
  const short = reply.spare.percent < 25;
  const spare = el(short ? "b" : "span", `${reply.spare.text} spare - ${reply.spare.percent}% of a stick`, { className: short ? "short" : "" });
  $("summary").replaceChildren(`Buy ${reply.sticks.length} sticks of ${show(reply.stick_in * INCH)} (${reply.sticks_used.toFixed(2)} used, `,
    spare, `), ${reply.waste_note}.`);
  const { length_mm: l, width_mm: w, height_mm: h } = reply.footprint, kg = reply.weight;
  const lb = (x) => `${(x * 2.20462).toFixed(0)} lb`;
  $("footprint").textContent = `${show(l)} long × ${show(w)} deep × ${show(h)} high (the rack alone: leveling feet and spool overhang not included). `
    + `Estimated weight, empty: ${kg.total_kg.toFixed(1)} kg (${lb(kg.total_kg)}): conduit ${kg.conduit_kg.toFixed(1)} kg, printed parts `
    + `${kg.printed_kg.toFixed(1)} kg (ASA at 1.07 g/cm³, ${typed("fill")}% solid). `
    + `Load: up to ${kg.spools_kg.toFixed(1)} kg (${lb(kg.spools_kg)}) of spools`
    + (kg.ballast_kg ? `, offset by ${kg.ballast_kg.toFixed(1)} kg (${lb(kg.ballast_kg)}) of ballast, ${kg.ballast_percent_of_spools.toFixed(0)}% of the spool weight` : "")
    + `. Fully loaded: ${kg.loaded_kg.toFixed(1)} kg (${lb(kg.loaded_kg)}).`;
  const s = reply.screws;
  $("screws").textContent = `M3 cap head screws: ${s.count}, one per EMT socket (${s.ends} conduit ends, ${s.clamps} sliding clamp rails), `
    + `M3 × ${s.length_mm} mm; buy about ${s.buy} with 10% spare.`;
  const { full, half } = reply.capacity;
  $("capacity").textContent = `${full} standard width (${show(inches("bigw") * INCH)}) spools on full depth`
    + (levels.some((l) => l.kind === "half") ? `, ${half} narrow (${show(inches("littlew") * INCH)}) on half depth, ${full + half} total.` : ".");
  fillTable("parts", ["In 3D view", "Printed part", "Qty", "File"],
    Object.entries(reply.parts).map(([kind, qty]) => [swatch(kind), kind, String(qty), stlLink(kind)]));
  fillTable("cuts", ["Cut", "Qty", "Use"], reply.cuts.map((c) => [show(c.cut_mm), String(c.qty), c.uses.join(", ")]));
  $("sticks").replaceChildren(...reply.sticks.map((s) => el("li", s.map((c) => show(c * INCH)).join(", "))));
  $("spools").replaceChildren(...reply.spools.map(spoolSvg));
  drawRack(reply).catch((e) => { $("error").textContent = `Could not draw the rack: ${e.message}`; });
}

// Runs once the field is committed, not on each keystroke: typing "10" must not pass through 1 bay and lose the switches.
function changeBays() {
  const wanted = typed("bays");
  if (!Number.isInteger(wanted) || wanted < 1 || wanted > 12) return update(); // the rules say what is wrong
  while (shownBays < wanted) {
    levels = JSON.parse(web.add_bay(JSON.stringify({ bays: shownBays, levels }))).levels;
    shownBays++;
  }
  shownBays = wanted;
  for (const level of levels) if (level.bays) level.bays = level.bays.slice(0, wanted);
  update();
}

async function start() {
  $("inputs").inert = true; // nothing typed before the listeners exist would be noticed
  for (const id of LENGTHS) {
    if (id in DEFAULTS) setInches(id, DEFAULTS[id]);
    else if (id in BLOCK_DEFAULTS) setInches(id, BLOCK_DEFAULTS[id]);
    else if (id in SPOOL_DEFAULTS) setInches(id, SPOOL_DEFAULTS[id] / INCH);
    else if (id === "kerf") setInches(id, 0.125);
    else if (id === "stick") setInches(id, 120);
    else remember(id);
  }
  const python = await loadPyodide();
  python.FS.mkdirTree("rack");
  for (const name of SOURCES) {
    const response = await fetch(`rack/${name}.py`);
    if (!response.ok) throw new Error(`rack/${name}.py: ${response.status}`);
    python.FS.writeFile(`rack/${name}.py`, await response.text());
  }
  web = python.pyimport("rack.web");
  report = python.pyimport("rack.report");
  table = await (await fetch("models/parts.json")).json();
  const link = location.hash.slice(1);
  if (link) {
    const state = JSON.parse(web.decode_state(link));
    if (state.error) $("error").textContent = state.error;
    else applyState(state);
  }
  $("inputs").addEventListener("input", (event) => {
    const { id } = event.target;
    if (id === "bays") return; // handled on "change"
    if (id === "units") return changeUnits();
    if (LENGTHS.includes(id)) remember(id);
    update();
  });
  $("bays").addEventListener("change", changeBays);
  $("inputs").addEventListener("submit", (event) => event.preventDefault());
  posts.show(posts.split());
  $("split_post").onclick = posts.toggle;
  $("join_post").onclick = posts.toggle;
  $("share").onclick = async (event) => { // copies the link instead of following it
    event.preventDefault();
    let text;
    try {
      await navigator.clipboard.writeText($("share").href);
      text = "✓ Copied";
    } catch {
      text = "Could not copy: right-click and copy the link address";
    }
    $("share").textContent = text;
    setTimeout(() => { $("share").textContent = "Copy link to this rack"; }, 2000);
  };
  $("add_full").onclick = () => {
    const firstHalf = levels.findIndex((l) => l.kind === "half");
    levels.splice(firstHalf < 0 ? levels.length : firstHalf, 0, { kind: "full", bays: null });
    update();
  };
  $("add_half").onclick = () => { levels.push({ kind: "half", bays: null }); update(); };
  $("download").onclick = () => {
    const url = URL.createObjectURL(new Blob([sheet], { type: "text/markdown" }));
    el("a", "", { href: url, download: "CUT_SHEET.md" }).click();
    URL.revokeObjectURL(url);
  };
  $("status").textContent = "";
  $("inputs").inert = false;
  update();
}

start().catch((e) => { $("status").textContent = ""; $("error").textContent = `The builder could not start: ${e.message}`; });

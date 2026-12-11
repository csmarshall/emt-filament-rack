# Rack Builder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A public web page where lengths and a level-by-bay grid produce a 3D drawing, a print list and a cut sheet (issue #8).

**Architecture:** `rack/model.py` grows to describe half levels, per-level bays and the raised option. A static page runs that same Python with Pyodide and draws the result with three.js, using a socket table generated from the connector STLs at build time.

**Tech Stack:** Python 3.12, uv, pytest, trimesh/manifold (build time only), Pyodide, three.js, GitHub Pages.

**Spec:** `docs/superpowers/specs/2026-12-11-rack-builder-design.md`. The throwaway planner `../rack_planner_spike.html` shows the intended editing and is not to be copied for its rules.

## Global Constraints

- Defaults: long 18", level height 12", depth 6" cut (`6*INCH + 26`), half depth `depth / 2`, bays 2, 4 full levels, raised on. They reproduce today's cut sheet exactly.
- The page's inputs are cut lengths; `web.build` converts with span = cut + 26 mm (`Params.cube`). `Params` stays centre to centre. Default inputs are the exact values (18" - 26 mm and so on), shown to two decimals, so the default reply equals the committed cut sheet.
- `rack/` modules used by the page import the standard library only.
- Modified connectors: bore 18.2, side holes 2.6; sliding clamp through bore 18.5. CC BY-SA 4.0 with credit to matttheamateur, on the page too, with the disclaimer.
- Stick 10 ft, kerf 1/8".
- Work on branch `8-rack-builder`, stacked on `1-model`. No push, and no enabling Pages, without the owner's OK.
- Commits end with the session's `Claude-Session:` line.
- Checks before every commit: `uv run pytest -q && uv run ruff check . && uv run mypy rack tools tests`.

## Review Focus

- Top level with a gap (`bays=3`, top `(True, False, True)`): two separate frames, every conduit end in a socket, no connector without a post under it.
- A level with every bay off: refused with a message, not drawn as floating posts.
- Blank, zero, negative or non-numeric input from the page: a readable message, never a traceback or a frozen page.
- Half depth so large or small that the clamp hits a connector (`depth - half_depth < 78 mm` or `half_depth < 78 mm`; the clamp is 78 mm long): refused.
- A wide design (`bays=8`, 10 levels): counts stay right and the page stays usable.

---

### Task 1: Model half levels, bays and raised

**Files:** Modify `rack/model.py`, `tests/test_rack.py`, `tools/make_cut_sheet.py` (CLI only). Create `tests/test_levels.py`.

**Interfaces (Produces):**
- `@dataclass(frozen=True) class Level: kind: Literal["full", "half"] = "full"; bays: tuple[bool, ...] | None = None` (None is every bay).
- `Params`: replaces `shelves: int` with `levels: tuple[Level, ...] = (Level(),) * 4` (the levels above the bottom frame); adds `half_depth: float | None = None` (None is `depth / 2`), `raised: bool = True` (False: `levels[0]` is the bottom frame, on the feet).
- `Node = tuple[int, int, int]` as now (column, row, level); row 2 is a clamp on a depth rail.
- `nodes(p)`, `pipes(p)`, `directions(p)`, `socket_directions(p)`, `connector_kind(p, node) -> str`, `part_counts(p)`, `cut_list(p)`, `pack(p)` keep their signatures.
- `kind_for(directions: set[Direction]) -> str`: `"5-way"`, `"4-way tee"`, `"3-way"` (three orthogonal), `"tee"` (opposite pair plus one), `"elbow"`.
- Row 2 nodes have kind `"sliding clamp"`, socket `(0,0,1)`.

Rules: half levels sit at `y = depth - half_depth .. depth`. Back posts run to the highest level using the column. Front posts stop at the top full level; half-level front posts start at a clamp on that level's depth rail, same cut length as any post. Depth rails stay one piece.

- [ ] **Step 1: Failing tests** in `tests/test_levels.py`:

```python
F, H = Level(), Level("half")

def test_defaults_are_todays_rack():
    assert part_counts(Params()) == {"3-way": 4, "4-way tee": 18, "5-way": 8, "foot plug": 6}

def test_two_half_levels():
    p = Params(levels=(F, F, H, H))
    assert part_counts(p) == {"3-way": 6, "4-way tee": 17, "5-way": 7, "sliding clamp": 3, "foot plug": 6}
    assert [(round(r.cut / INCH, 2), r.qty) for r in cut_list(p)] == [(16.98, 26), (10.98, 18), (6.0, 9), (2.49, 6)]

@pytest.mark.parametrize("bad", [
    {"levels": (H, F)}, {"levels": (Level(bays=(True, False)), F)}, {"levels": (F, Level(bays=(False, False)))},
    {"levels": (F, Level(bays=(True,)))}, {"levels": (F, H), "half_depth": 70.0}, {"levels": (F, H), "half_depth": 140.0},
    {"bay_width": float("nan")}, {"depth": -1.0}, {"raised": False, "levels": ()}])
def test_refused(bad):
    with pytest.raises(ValueError):
        Params(**bad)

def test_gap_in_top_level():
    p = Params(bays=3, levels=(F, Level(bays=(True, False, True))))
    top = [n for n in nodes(p) if n[2] == 2]
    assert len(top) == 8 and {connector_kind(p, n) for n in top} == {"3-way"}

def test_wide_design():
    p = Params(bays=8, levels=(F,) * 10)
    assert part_counts(p)["foot plug"] == 18 and len(nodes(p)) == 9 * 2 * 11
```
Add `test_unraised`: `Params(raised=False)` has 4 levels of nodes, no 431.2 mm post, and `level_z(0)` equals today's bottom height.

- [ ] **Step 2:** `uv run pytest tests/test_levels.py -q`, expect FAIL (no `Level`).
- [ ] **Step 3:** Implement. Validation lives in `Params.__post_init__`; messages name the input. In `tests/test_rack.py` replace uses of `shelves`; `test_design_counts` values must not change.
- [ ] **Step 4:** All checks pass; `uv run python -m tools.make_cut_sheet` leaves `git diff docs README.md` empty. `--shelves N` stays; add `--half N`, `--half-depth-in`, `--no-raised`.
- [ ] **Step 5:** Commit `feat(#8): model half levels, bays per level and raised`.

### Task 2: Tee, elbow and sliding clamp parts

**Files:** Modify `rack/connectors.py`, `tools/make_connectors.py`, `tests/test_connectors.py`. Create `tools/make_clamp.py`, `tests/test_clamp.py`.

**Interfaces:** `connectors.FILES` gains `"tee": "emt_5_inch_tee.stl"`, `"elbow": "emt_5_inch_elbow.stl"`. `make_clamp.build() -> trimesh.Trimesh` (from `emt_5_inch_through_tee.stl`), `make_clamp.THROUGH_BORE = 18.5`. Outputs `models/connectors/emt_{tee,elbow,sliding_clamp}_m3.stl`.

- [ ] **Step 1: Failing tests:** the parametrized connector test now covers tee and elbow through `FILES`. `tests/test_clamp.py`: `test_clamp` asserts watertight, one body, through bore 18.5 and socket bore 18.2 (±0.05), socket floor 13.0 mm (±0.1) from the through-bore axis, and 2.6 mm side holes reaching both bores. If the author's part has no hole into the through bore, drill one on its outer side, 90° from the socket.
- [ ] **Step 2:** Run, expect FAIL.
- [ ] **Step 3:** Implement, reusing `bore_cutter` and `set_screw_holes`; the through bore is a cylinder along the author's axis with the mouth lead-in at both ends.
- [ ] **Step 4:** Checks pass. Render the clamp and show the owner before printing advice.
- [ ] **Step 5:** Commit `feat(#8): tee, elbow and sliding clamp for the builder`.

### Task 3: Placement and report in standard-library modules

**Files:** Create `rack/place.py`, `rack/report.py`, `rack/web.py`, `tools/make_parts_table.py`, `models/parts.json`, `tests/test_web.py`. Modify `rack/connectors.py`, `tools/make_cut_sheet.py`, `tools/make_diagrams.py`.

**Interfaces (Produces):**
- `parts.json`: `{kind: {"stl": str, "sockets": [[x,y,z]...], "centre": [x,y,z]}}` for every printed kind but the foot plug. For the clamp, `centre` is the point on the through axis under the socket, and `"axis": [x,y,z]` is the through direction.
- `place.matrix(part: dict, needed: set[Direction], position: tuple[float, float, float], axis: Direction | None = None) -> list[list[float]]` (proper rotations only; ValueError when none fits). `connectors.placement` uses it.
- `report.tables(p) -> str`, `report.sheet(p) -> str` (moved from `make_cut_sheet`).
- `web.build(request: str, parts: str) -> str`. Request: `{"long","level_height","depth","half_depth","bays","levels":[{"kind","bays":[bool]}],"raised"}`, cut lengths in inches. Reply: `{"error": str}` or `{"parts":{kind:qty},"cuts":[{"cut_in","cut_mm","qty","uses"}],"sticks":[[cut_in]],"sheet_md":str,"meshes":[{"kind","matrix"}],"pipes":[{"from":[x,y,z],"to":[x,y,z]}]}` in mm. Every `ValueError`, `KeyError` and `TypeError` becomes `error`.

- [ ] **Step 0:** `model.add_bay(levels: tuple[Level, ...], bays: int) -> tuple[Level, ...]` (spec, "Adding a bay"), reachable from the page through `web`. Test: with patterns tall, tall, short the new bay is third and tall; with short, tall, tall it is last and tall; a tie takes the rightmost pattern.
- [ ] **Step 1: Failing tests** in `tests/test_web.py`: `test_default_reply_matches_cut_sheet` (`sheet_md == (ROOT/"docs/CUT_SHEET.md").read_text()`); `test_bad_input_is_an_error` over `""`, `"{}"`, `"long": null`, `"long": "abc"`, `"bays": 0`; `test_meshes_cover_nodes` with half levels and a top gap (one mesh per node plus foot plugs); `test_parts_json_is_current` (regenerating in memory equals the file); `test_stdlib_only` (subprocess `python -I -S -c` with `sys.path` set to the repo root, imports `rack.web`).
- [ ] **Step 2:** Run, expect FAIL.
- [ ] **Step 3:** Implement. The existing conduit-seating test in `test_rack.py` is also parametrized over `Params(levels=(F, F, H, H))` and the gap design, with clamps placed.
- [ ] **Step 4:** Checks pass; regenerate diagrams and confirm the default images are unchanged in content.
- [ ] **Step 5:** Commit `feat(#8): browser-safe placement, report and build entry point`.

### Task 4: The page

**Files:** Create `web/index.html`, `web/app.js`, `web/style.css`, `tools/build_site.py`, `tests/test_site.py`. Modify `.gitignore` (add `site/`), `README.md`.

**Interfaces:** Consumes `web.build`. `build_site.build(out: Path) -> None` copies `web/`, `rack/*.py`, `models/parts.json`, the modified STLs, foot plug STL, licence texts and `DISCLAIMER.md` into `out`.

- [ ] **Step 1: Failing test:** `test_site_is_complete`: after `build(tmp_path)`, every `stl` named in `parts.json` and `rack/web.py` exist under `tmp_path`, and `index.html` contains `matttheamateur`, `CC BY-SA 4.0` and a link to the disclaimer.
- [ ] **Step 2:** Run, expect FAIL.
- [ ] **Step 3:** Implement. Inputs are cut lengths in inches with the centre-to-centre length beside each; the level grid as in the planner (bay switches only on half levels and the top level); print and cut tables at the top of the right column, then the orbit view; sticks to buy and fraction used; spool capacity (`reply["capacity"]`, spool widths editable, 70 and 55 mm assumed); spool side view (spec, Outputs), its geometry in a tested `model.spool_fit(diameter, rail_spacing, pitch)`; print list with STL download links; cut table, stick layout and a "download cut sheet" button; errors shown in place while the last good drawing stays. Pyodide and three.js load from a CDN at exact versions, the current stable ones, each written once in `app.js`; show "loading" until ready.
- [ ] **Step 4:** Checks pass. Then `uv run python -m tools.build_site --out site && python3 -m http.server -d site 8000`; in a browser confirm the default counts equal `docs/CUT_SHEET.md`, try each Review Focus case, check the console is clean, and screenshot for the owner.
- [ ] **Step 5:** Commit `feat(#8): rack builder page`.

### Task 5: Publish

**Files:** Create `.github/workflows/pages.yml`. Modify `README.md`.

- [ ] **Step 1:** Workflow on push to `main`: `uv sync`, `uv run python -m tools.build_site --out site`, upload and deploy with the official Pages actions.
- [ ] **Step 2:** Link the page from the README.
- [ ] **Step 3:** Commit `ci(#8): deploy the rack builder to Pages`.
- [ ] **Step 4:** Ask the owner before pushing, opening the PR and enabling Pages; after deploy, repeat Task 4 Step 4 against the public URL.

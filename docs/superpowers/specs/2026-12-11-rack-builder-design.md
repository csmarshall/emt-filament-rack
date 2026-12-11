# Interactive rack builder (issue #8)

## Intent
Enter a few lengths, then lay out levels and bays, and get a drawing of the whole rack, the list of parts to print and the conduit cut sheet, for any such rack rather than only the one in this repo.

## Inputs
| Input | Meaning | Default |
|---|---|---|
| long | width of each bay, and the post length under the first shelf when raised | 16.98" cut |
| level height | spacing between levels, full and half alike | 10.98" cut |
| medium | depth of a full level | 6" cut |
| small | depth of a half level, for small specialty spools | 2.49" cut |
| bays | columns side by side | 2 |
| levels | a list, bottom up, each full or half. Bays can be switched off on half levels, and on the top level whether full or half; every other full level runs every bay | 4 full |
| raised | bottom frame, then `long` posts up to the first level. Off: the first level is the bottom frame, on the feet | on |

The numbers typed are **cut lengths** (the conduit as sawn); the page shows centre to centre (cut + 26 mm) beside each. `rack.model.Params` stays centre to centre; the page's entry point converts. For bays and levels the cut length is that of the width rail and post. The defaults reproduce today's rack exactly. Levels are edited as in the throwaway planner; bay switches exist on half levels and on the top level. Removing bays lower down would add another cut length and cost rigidity, for little use.

## Adding a bay
A new bay takes the pattern of levels (its height) that most existing bays have, a tie going to the rightmost, and is inserted just right of the last bay with that pattern.

## Half levels
- Full height, half depth, always above the full levels, against the back.
- The back posts carry straight on up. The front posts stand on a **sliding clamp** on each depth rail of the top full level, `small` forward of the back; the depth rail stays one piece.
- Above the first half level, half levels use the ordinary connectors, with width rails and depth rails like any level.
- Sliding clamp: 18.5 bore over the depth rail, one 18.2 socket upward, 2.6 mm M3 set screw holes in both. Made from the author's through tee at its full 78 mm length, so `small` must leave 78 mm of depth at both ends; whose socket sits the same 13 mm from the bore axis as a connector's, so post cut lengths do not change.

## Connectors
The kind at each position follows from the directions it needs: 5-way, 4-way tee, 3-way, and with bays switched off, tee or elbow. All are modified like today's three (18.2 bores, M3 holes). Posts run from the feet up to the highest level that uses them.

## Outputs
- 3D drawing of the assembled rack, from the real connector meshes, that can be rotated.
- Side view, to scale, of a 1 kg and a 0.5 kg spool resting on a full and on a half shelf, with the room left under the shelf above. Spool diameters are editable (200 and 160 mm, assumed).
- Print list: each part, quantity and STL download.
- A "cut with a tube cutter" checkbox (on: nothing lost per cut), else a per-cut waste box (default 1/8"); the stick figures say which they assume.
- Sticks to buy and the fraction used; how many 1 kg spools fit the full shelves and 0.5 kg the half shelves (bay cut length over spool width, widths editable, 70 and 55 mm assumed; the raised bottom frame holds none).
- Cut sheet: lengths and quantities, and a per-stick layout (10 ft sticks, 1/8" kerf).
- Warnings or refusal for: a shelf under another whose post is shorter than that shelf's spool diameter, connector arms colliding (any span under 3.07"), a piece longer than a stick, a full level above a half level, half depth too close to full depth for the clamp to fit.

## Goals and non-goals
Goals: one set of rules (`rack/model.py`) shared by the repo's tools and the page; usable by visiting a URL.
Non-goals: load or stability calculations, prices, saving designs on a server, slicing or sending prints.
Anti-goals: a page whose numbers differ from the repo's cut sheet for the same inputs.

## Constraints
- Connectors are matttheamateur's, CC BY-SA 4.0: any page serving them credits the author and states the licence.
- The disclaimer (nothing load tested) is shown on the page.
- The sliding clamp, tee, elbow and foot plug are not yet print tested.

## Approaches
1. Chosen: a static page on GitHub Pages running the repo's Python with Pyodide. One copy of the rules; a few seconds on first load.
2. Rewrite the rules in JavaScript: instant load, two copies that drift. Rejected.
3. A local Python app: simple, but nobody can visit it. Rejected.

## Left to the builder
Page layout, the 3D library, how the socket-direction table that the drawing needs is generated (it must come from the same code that reads the STLs, with a test that fails when stale), and the deploy workflow. `rack.model` must stay importable with the standard library only.

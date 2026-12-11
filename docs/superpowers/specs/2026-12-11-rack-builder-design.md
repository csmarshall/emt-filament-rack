# Interactive rack builder (issue #8)

## Intent
Enter a few lengths and shelf counts and get a drawing of the whole rack, the list of parts to print and the conduit cut sheet, for any size of rack rather than only the one in this repo.

## Inputs
| Input | Meaning | Default |
|---|---|---|
| long | width of each bay, and the post length under the first shelf when raised | 18" |
| full shelf height | spacing between full shelves | 12" |
| medium | depth, front to back | 7.02" (6" cut) |
| small | spacing of half shelves | 6" (builder's call) |
| bays | columns side by side | 2 (builder's call) |
| full shelves | count; always below the half shelves | 4 |
| half shelves | count | 0 |
| raised | bottom frame, then `long` posts up to the first full shelf. Off: the first full shelf is the bottom frame, on the feet | on |

All lengths are centre to centre, as `rack.model.Params` has them; the page shows the resulting cut length beside each (builder's call). The defaults reproduce today's rack exactly.

## Half shelves
- Always above the full shelves. They share one uncut post section per post, from the top full shelf to a top frame of 3-way corners and 4-way tee middles. The section's centre-to-centre length is `half shelves x small`.
- The top frame counts as one of the half shelves. N half shelves are N-1 sliding shelves plus the top frame. With 0, the top full shelf is the top frame, as today.
- A sliding half shelf is a front and a back width rail per bay, no depth rails (builder's call, stated to the user). The top frame keeps its depth rails, so no socket is left open.
- Sliding parts: bore 18.5 over the post, 18.2 socket(s) for the rail, 2.6 mm M3 set screw holes. Corner posts use the author's through tee, modified. Middle posts need two opposite sockets, made from the author's through 5-way with the third socket unused or removed.

## Outputs
- 3D drawing of the assembled rack, from the real connector meshes, that can be rotated.
- Print list: each part, quantity and STL download.
- Cut sheet: lengths and quantities, and a per-stick layout (10 ft sticks, 1/8" kerf).
- Warnings or refusal for impossible sizes (connector arms colliding, a piece longer than a stick, half shelves too close for the sliding parts).

## Goals and non-goals
Goals: one set of rules (`rack/model.py`) shared by the repo's tools and the page; usable by visiting a URL.
Non-goals: load or stability calculations, prices, saving designs on a server, slicing or sending prints.
Anti-goals: a page whose numbers differ from the repo's cut sheet for the same inputs.

## Constraints
- Connectors are matttheamateur's, CC BY-SA 4.0: any page serving them credits the author and states the licence.
- The disclaimer (nothing load tested) is shown on the page.
- The sliding parts and the foot plug are not yet print tested.

## Approaches
1. Chosen: a static page on GitHub Pages running the repo's Python with Pyodide. One copy of the rules; a few seconds on first load.
2. Rewrite the rules in JavaScript: instant load, two copies that drift. Rejected.
3. A local Python app: simple, but nobody can visit it. Rejected.

## Left to the builder
Page layout, the 3D library, how the socket-direction table that the drawing needs is generated (it must come from the same code that reads the STLs, with a test that fails when stale), and the deploy workflow. `rack.model` must stay importable with the standard library only.

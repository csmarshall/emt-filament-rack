# emt-filament-rack

A freestanding filament spool rack built from 1/2" EMT conduit and printed connectors: two 18" bays, depth rails cut to 6" (about 7" between rail centres), four shelves on a 12" pitch.

> **Use at your own risk.** Nothing here has been printed or load tested, and no load rating is stated or implied. Read the [disclaimer](DISCLAIMER.md).

![Assembled rack](docs/images/rack_assembled.png)

*Rendered from the model with the real connector meshes (green: 3-way, orange: 4-way tee, blue: 5-way). Black: foot plugs; leveling feet are not drawn. [Exploded view](docs/images/rack_exploded.png).*

## Parts

Connectors are [matttheamateur's 1/2" EMT Conduit Connectors](https://www.printables.com/model/1402250-12-emt-conduit-connectors) (CC BY-SA 4.0), in [`third_party/`](third_party/matttheamateur-emt-connectors/). Print the versions in [`models/connectors/`](models/connectors/), modified to an 18.2 mm bore, M3 set screw holes on more than one side of most sockets (use one screw per conduit end, on whichever side suits), and, on the 5-way, three corner braces rebuilt to match the fourth (CC BY-SA 4.0). The threads through a top face are cut 0.3 mm wider, a size not yet proven in print ([`models/hole_picks.json`](models/hole_picks.json) lists the spots). The [foot plug](models/foot_plug.stl) is our own design. Each one takes a 1/4-20 x 20 mm screw-in insert nut ([Hillman 881673](https://shop.hillmangroup.com/product/screw-in-wood-insert-nut-1420x20mm/01tTU000008Xnx3YAC)) and a metal-stem 1/4-20 leveling foot (not yet chosen).

<!-- generated: tables -->
| Nominal span | Cut length | Qty | Use |
|---|---|---|---|
| 18" | 16.98" (431.2 mm) | 26 | leg, width rail |
| 12" | 10.98" (278.8 mm) | 18 | vertical |
| 7.02" | 6.00" (152.4 mm) | 15 | depth rail |

59 pieces, 729.0" of conduit, 7 sticks of 10 ft to buy (6.07 used), assuming a tube cutter, which loses nothing per cut. Top shelf rail centres are 55.7" above the bottom of the foot plugs, before adding the leveling feet (calculated).

| Printed part | Qty |
|---|---|
| 3-way | 4 |
| 4-way tee | 18 |
| 5-way | 8 |
| foot plug | 6 |
<!-- end generated -->

Per-stick layout: [docs/CUT_SHEET.md](docs/CUT_SHEET.md).

## Assembly

- **Every set screw hole is M3 (0.5 mm pitch).** Holes that print upright have a modelled thread. Holes that print sideways are plain 2.6 mm holes that the screw taps itself: with a 0.4 mm nozzle a sideways M3 thread's grooves are narrower than the printed line, so the slicer fills them in ([#46](https://github.com/csmarshall/emt-filament-rack/issues/46)). Drive the screw in slowly the first time. A bigger screw would not help much: by estimate (groove width against the 0.42 mm line, not tested), sideways threads only start to print at about M6, which is too big for these 3.9 mm socket walls. Each printed connector and clamp has "M3" engraved beside one hole only, so you can still tell what fits years later. Use an M3 × 5 mm cap head screw, one per socket that takes conduit.
- Bottom frame: a full rectangle. Screw an insert nut, narrow end first, into each foot plug from the collar end until it stops (its end then sits 0.5 mm inside the collar face), press the plug up into each of the six bottom sockets, and thread a foot into the insert. If a plug is loose, an M3 set screw in the connector's hole keeps it in.
- Below the top level, 4-way tees go at the four corners (vertical pair, one width rail, one depth rail) and 5-ways at the two middle posts (vertical pair, two width rails, one depth rail).
- On the top level, 3-ways go at the corners and 4-way tees at the middle posts, so no socket is left open. Rotating a part covers every position, so nothing is mirrored.
- Spools stand on edge across the front and back width rails, 178 mm apart. A spool under about 161 mm across would drop between them.

## Print order

For the first test, open [`models/test_print_U1_ASA.3mf`](models/test_print_U1_ASA.3mf) in Snapmaker Orca with File > Open Project: one foot plug (screw the insert into it) and the author's test socket (press the plug into it). It uses the stock Generic ASA profile (260 C, 90 C textured PEI), 6 walls and a 5 mm brim; there is no stock ASA-CF profile, so check your spool's label and use a hardened nozzle. It slices in Snapmaker Orca's command line; it has not been printed.

1. `emt_5_inch_test_cap.stl`, and push a real piece of your conduit into it.
2. One connector from `models/connectors/` and one foot plug (collar down); test-fit again.
3. The full batch.

The connectors' author printed in PETG, 0.28 mm layers, 4 walls, 15% infill, and writes "I don't know that I would use this for anything very structural". The author's sockets have holes for 4 mm screws, resized here for M3. This build plans on ASA-CF (hardened nozzle; stiff but brittle, so thin socket walls can crack), a screw in each joint and cross-bracing. None of that is [settled](https://github.com/csmarshall/emt-filament-rack/issues/5) or tested yet.

## Rack builder

Enter your own lengths and shelf layout and get a drawing, a print list and a cut sheet. Run it locally with `uv run python -m tools.build_site && python3 -m http.server -d site`. It is live at https://csmarshall.github.io/emt-filament-rack/. Every setting is kept in the link (the part after `#`), so copying the address bar, or the link box on the page, returns you to the same rack.

## Rebuilding

```sh
uv sync
uv run python -m tools.make_cut_sheet     # docs/CUT_SHEET.md and the tables above
uv run python -m tools.make_foot_plug     # models/foot_plug*.stl and .step; --pitch sets the thread
uv run python -m tools.make_test_print    # the U1 test plate; reads the profiles inside Snapmaker Orca
uv run python -m tools.make_diagrams      # needs OpenSCAD
uv run pytest
```

For another size, both generators take `--bays`, `--shelves`, `--pitch-in`, `--depth-in` and `--out DIR`. `LOG_LEVEL` or `--log-level` sets verbosity.

Assumptions and open questions: [docs/HANDOFF.md](docs/HANDOFF.md). Licences: [LICENSE.md](LICENSE.md).

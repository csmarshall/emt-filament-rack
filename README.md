# emt-filament-rack

A freestanding filament spool rack built from 1/2" EMT conduit and printed connectors: two 18" bays, depth rails cut to 6" (about 7" between rail centres), four shelves on a 12" pitch.

> **Use at your own risk.** Nothing here has been printed or load tested, and no load rating is stated or implied. Read the [disclaimer](DISCLAIMER.md).

![Assembled rack](docs/images/rack_assembled.png)

*Rendered from the model with the real connector meshes (orange: 4-way tee, blue: 5-way). Black: foot plugs; leveling feet are not drawn. [Exploded view](docs/images/rack_exploded.png).*

## Parts

Connectors are [matttheamateur's 1/2" EMT Conduit Connectors](https://www.printables.com/model/1402250-12-emt-conduit-connectors) (CC BY-SA 4.0), unmodified, in [`third_party/`](third_party/matttheamateur-emt-connectors/). The [foot plug](models/foot_plug.stl) is our own design. Each one takes a 1/4-20 x 20 mm screw-in insert nut ([Hillman 881673](https://shop.hillmangroup.com/product/screw-in-wood-insert-nut-1420x20mm/01tTU000008Xnx3YAC)) and a metal-stem 1/4-20 leveling foot (not yet chosen).

<!-- generated: tables -->
| Nominal span | Cut length | Qty | Use |
|---|---|---|---|
| 18" | 16.98" (431.2 mm) | 26 | leg, width rail |
| 12" | 10.98" (278.8 mm) | 18 | vertical |
| 7.02" | 6.00" (152.4 mm) | 15 | depth rail |

59 pieces, 729.0" of conduit, 7 sticks of 10 ft with a 0.125" kerf. Top shelf rail centres are 55.7" above the bottom of the foot plugs, before adding the leveling feet (calculated).

| Printed part | Qty |
|---|---|
| 4-way tee | 20 |
| 5-way | 10 |
| foot plug | 6 |
<!-- end generated -->

Per-stick layout: [docs/CUT_SHEET.md](docs/CUT_SHEET.md).

## Assembly

- Bottom frame: a full rectangle. Screw an insert nut into each foot plug from the collar end, press the plug up into each of the six bottom sockets, and thread a foot into the insert. If a plug is loose, a 4 mm screw through the connector's hole keeps it in.
- 4-way tees go at the four corners of every level (vertical pair, one width rail, one depth rail); 5-ways at the two middle posts (vertical pair, two width rails, one depth rail). Rotating a part covers every position, so nothing is mirrored.
- On the top level the upward sockets stay empty.
- Spools stand on edge across the front and back width rails, 178 mm apart. A spool under about 161 mm across would drop between them.

## Print order

For the first test, open [`models/test_print_U1_ASA.3mf`](models/test_print_U1_ASA.3mf) in Snapmaker Orca with File > Open Project: the insert coupon, one foot plug and the author's test socket (about 58 g, 2 h 24 m as sliced). It uses the stock Generic ASA profile (260 C, 90 C textured PEI), 6 walls and a 5 mm brim; there is no stock ASA-CF profile, so check your spool's label and use a hardened nozzle. It slices in Snapmaker Orca's command line; it has not been printed.

1. `emt_5_inch_test_cap.stl`, and push a real piece of your conduit into it. Then `models/insert_coupon.stl`, to find the pilot hole your insert wants (7.0 to 9.0 mm in 0.25 steps; the clipped corner is the 7.0 end).
2. One 4-way tee, one 5-way and one foot plug (collar down); test-fit again.
3. The full batch.

The connectors' author printed in PETG, 0.28 mm layers, 4 walls, 15% infill, and writes "I don't know that I would use this for anything very structural". The sockets already have holes for 4 mm screws. This build plans on ASA-CF (hardened nozzle; stiff but brittle, so thin socket walls can crack), a screw in each joint and cross-bracing. None of that is [settled](https://github.com/csmarshall/emt-filament-rack/issues/5) or tested yet.

## Rebuilding

```sh
uv sync
uv run python -m tools.make_cut_sheet     # docs/CUT_SHEET.md and the tables above
uv run python -m tools.make_foot_plug     # models/*.stl and *.step; --pilot sets the insert hole
uv run python -m tools.make_test_print    # the U1 test plate; reads the profiles inside Snapmaker Orca
uv run python -m tools.make_diagrams      # needs OpenSCAD
uv run pytest
```

For another size, both generators take `--bays`, `--shelves`, `--pitch-in`, `--depth-in` and `--out DIR`. `LOG_LEVEL` or `--log-level` sets verbosity.

Assumptions and open questions: [docs/HANDOFF.md](docs/HANDOFF.md). Licences: [LICENSE.md](LICENSE.md).

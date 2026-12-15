# Handoff

Status: model, cut sheet and diagrams exist. Nothing has been printed, cut, assembled or load tested.

Labels: **measured** (from files or objects), **calculated** (derived from other values), **assumed** (not checked).

## Values

| Item | Value | Label | Notes |
|---|---|---|---|
| Connector bore | 18.00 mm | measured | From the STLs, not from prints. |
| Modified connector bore | 18.20 mm | measured | Picked from a printed 15 mm coupon: 18.1 snug, 18.2 a little looser. `models/connectors/`. |
| Set screws | M3: modelled thread where the hole prints upright, plain 2.6 mm self-tap hole where it prints sideways | partly tried | A hole size coupon showed the slicer fills a sideways M3 thread (0.4 mm nozzle), so sideways holes are self-tapped (#46). 2.6 mm is a starting size: one sideways coupon bar held at about 2.75 mm, another with identical gcode did not. |
| 5-way single socket bore | 18.30 mm | measured | Looser than the rest; it takes the depth rail. An earlier reading was 18.39 mm. |
| Socket depth | 26.0 mm (5-way single 26.3) | measured | From the STLs. |
| Centre cube | 26 mm | measured | The tests check the seat position in the placed meshes. |
| Conduit OD | 17.93 mm | assumed | EMT varies; measure your sticks. 0.07 mm total clearance is very tight. |
| Stick length | 10 ft | assumed | |
| Waste per cut | none | assumed | Conduit is cut with a tube cutter. With a saw, allow about the blade width. |
| Cut length | span - 26 mm | calculated | |
| Counts, cut list, 7 sticks | see CUT_SHEET.md | calculated | 729.0" cannot fit 6 sticks, so 7 is the minimum. |
| Top shelf height | about 55.7" | calculated | Above the bottom of the foot plugs; add the leveling foot height. |
| Foot plug | 17.7 mm stem with six crush ribs to 18.35 mm, 25.5 mm long, 4 mm x 26 mm collar, bored through | calculated | Fit in a printed socket is untested. The foot replaces the foot cap and stubs of the original brief. |
| Insert nut | Hillman 881673, 1/4-20 x 20 mm, headless, hex drive | assumed | Product page; outer thread diameter not listed. |
| Insert cavity | threaded: body taper 8.9 to 7.5 plus 0.2, groove 1.86 deep | calculated | From hand measurements of one insert; stud hole 7.5 mm runs through, with a 7.0 mm lip that stops the insert 0.5 mm inside the collar face. |
| Insert thread pitch | 3.075 mm | measured | 12.3 mm over the tips of the first and fifth lobes, divided by 4. |
| Spool size | 197 to 205 mm OD, 55 to 75 mm wide | assumed | |
| Depth rail cut | 6.00" (178.4 mm between rail centres) | assumed | Chosen so the spool sits like on the printed-bracket rack; the brief's original was 8" centres. |
| Spool centre above rail axis | about 63 mm (old rack: 65 mm) | calculated | 200 mm spool. |
| Spool hang below rail axis | about 37 mm | calculated | 200 mm spool. |
| Front-to-back post spacing | 178.4 mm | calculated | Narrower than the 203 mm first planned, so the rack tips more easily. |
| Spools per shelf / total | about 12 / 48 | assumed | |
| Licence of connectors | CC BY-SA 4.0 | measured | Read from the author's model PDF; the web page text did not show it. |

## Open questions

1. Whether the printed thread takes the insert cleanly: clearances are guesses. The wall outside the groove is about 2.6 mm.
2. Leveling foot: not chosen. Its nut or hex should bear on the plug's bottom face, so the load does not hang on the insert's threads. A stud up to about 29 mm fits.
3. Press fit: whether 18.35 mm ribs grip without splitting the connector is untested; tune `RIB_TIP_D`.
4. A retaining screw through the connector goes into the 2.6 mm wall outside the insert thread; check it clears.
5. Does the friction fit work at all in ASA-CF on the U1? ASA and CF change shrinkage; the author's fit was PETG.
6. Set screws: print `models/connectors/`, where the author's 3.48 mm side holes are filled and M3 holes are cut at the spots in `models/hole_picks.json` (a modelled thread where the hole prints upright, a 2.6 mm self-tap hole where it prints sideways) (chosen with `tools/make_hole_picker.py`).
7. Cross-bracing: not designed.
8. Strength of the horizontal sockets under shelf load: not analysed.
9. Print settings for ASA-CF: not verified. The one shipped 3MF is a test plate on the stock Generic ASA profile, checked by slicing only.

## Checks and their limits

`uv run pytest` checks counts against the design brief and places the author's meshes in the model and probes each conduit end for an empty bore, walls beside it and a seat where the cut length expects it. The probes are points, not a full interference check. It cannot tell whether real conduit fits a printed socket, or whether the rack is strong or stable.

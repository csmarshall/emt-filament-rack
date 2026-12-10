# Handoff

Status: model, cut sheet and diagrams exist. Nothing has been printed, cut, assembled or load tested.

Labels: **measured** (from files or objects), **calculated** (derived from other values), **assumed** (not checked).

## Values

| Item | Value | Label | Notes |
|---|---|---|---|
| Connector bore | 18.00 mm | measured | From the STLs, not from prints. |
| 5-way single socket bore | 18.30 mm | measured | Looser than the rest; it takes the depth rail. An earlier reading was 18.39 mm. |
| Socket depth | 26.0 mm (5-way single 26.3) | measured | From the STLs. |
| Centre cube | 26 mm | measured | The tests check the seat position in the placed meshes. |
| Conduit OD | 17.93 mm | assumed | EMT varies; measure your sticks. 0.07 mm total clearance is very tight. |
| Stick length | 10 ft | assumed | |
| Kerf | 1/8" | assumed | A tube cutter loses less; a chop saw may differ. |
| Cut length | span - 26 mm | calculated | |
| Counts, cut list, 7 sticks | see CUT_SHEET.md | calculated | 746.8" plus kerfs cannot fit 6 sticks, so 7 is the minimum. |
| Top shelf height | about 58.5" | calculated | Uses the drafted foot cap's 55 mm height and 30 mm socket. |
| Foot cap dimensions | 18.42 mm socket, 30 mm deep, 4 mm floor, 38 mm flange, 55 mm tall | assumed | From the written description; the draft files are not in the repo. |
| Exposed stub above cap | about 20 mm | calculated | |
| Spool size | 197 to 205 mm OD, 55 to 75 mm wide | assumed | |
| Depth rail cut | 6.00" (178.4 mm between rail centres) | assumed | Chosen so the spool sits like on the printed-bracket rack; the brief's original was 8" centres. |
| Spool centre above rail axis | about 63 mm (old rack: 65 mm) | calculated | 200 mm spool. |
| Spool hang below rail axis | about 37 mm | calculated | 200 mm spool. |
| Front-to-back post spacing | 178.4 mm | calculated | Narrower than the 203 mm first planned, so the rack tips more easily. |
| Spools per shelf / total | about 12 / 48 | assumed | |
| Licence of connectors | CC BY-SA 4.0 | measured | Read from the author's model PDF; the web page text did not show it. |

## Open questions

1. Insert nut pilot hole: unknown. `insert_pilot_d = 8.0` in the cap draft (not in this repo) is a placeholder until the 7.0 to 9.0 mm coupon is printed.
2. Leveling foot: not chosen. The 3/8-16 POWERTEC foot does not fit the 1/4-20 insert.
3. Foot cap socket (18.42 mm) against connectors (18.00 mm): harmonise after fit tests.
4. Does the friction fit work at all in ASA-CF on the U1? ASA and CF change shrinkage; the author's fit was PETG.
5. Set screws: the sockets already have the author's holes for 4 mm screws, so do not drill a second set. Screw length and type, and whether the screws also go into the conduit, are undecided.
6. Cross-bracing: not designed.
7. Strength of the horizontal sockets under shelf load: not analysed.
8. Print settings for ASA-CF: not verified, so no 3MF projects are shipped.

## Optional change

The top level could use four 3-ways and two 4-way tees, which saves some plastic and leaves no open sockets. The design as decided keeps 4-way tees and 5-ways.

## Checks and their limits

`uv run pytest` checks counts against the design brief and places the author's meshes in the model and probes each conduit end for an empty bore, walls beside it and a seat where the cut length expects it. The probes are points, not a full interference check. It cannot tell whether real conduit fits a printed socket, or whether the rack is strong or stable.

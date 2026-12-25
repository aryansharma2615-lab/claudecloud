# Farmhand v3: one fixed arm with a rake (generated: `sim/rake_arm.py`, then `sim/rake_strength.py`)

Upper arm 325 mm, forearm 275 mm, rake 375 mm, post at X 460 (between the printers). **Station sizes, handle position and all
friction/magnet forces are ASSUMED until measured.** This is geometry and hand calculation, not a physical test.

## Clearance (box model, static poses)
| Lane | Smallest gap, bed excluded |
|---|---|
| H2S left | 10 mm |
| H2S middle | 10 mm |
| H2S right | 10 mm |
| Ender left | 16 mm |
| Ender middle | 16 mm |
| Ender right | 16 mm |

- Door: pull the handle edge to 40 deg, go round the edge, push from inside to 100 deg, later swing it shut. All solved, one elbow side per phase.
- Every in-between move has a collision-checked path. 702 extra poses checked between the solved ones: 0 hits.
- Print height limit: 110 mm (H2S, bed lowered to 150), 70 mm (Ender, nozzle parked 250 above the bed).

## Joint strength (blade capped at 40 N = 4.1 kg; door start at 64 N)
| Joint | Needs N*m | Has N*m | Used | Margin |
|---|---|---|---|---|
| J1 shoulder | 19.8 | 39.0 | 51 % | 2.0x |
| J2 elbow | 17.6 | 29.3 | 60 % | 1.7x |
| Wrist | 5.7 | 8.0 | 71 % | 1.4x |

J1 = NEMA 17 + 27:1 planetary + 4:1 belt. J2 = same gearmotor + 3:1 belt. Wrist = NEMA 17 + 5:1 planetary + 4:1 belt.
Load on the gearbox output shafts: J1 5.2, J2 6.2 N*m. Check against the gearbox datasheet before buying.

## Sag and accuracy at the blade
- Constant droop, fully stretched: 0.58 mm (beam theory). It is the same every time, so calibration removes most of it.
- Pressing the blade down with 1 kg moves it 1.68 mm.
- 40 N sideways bends the rake stick 1.6 mm; tube stress 24 MPa against ~215 MPa yield (6063-T6).

| Height error | mm (ASSUMED unless computed) |
|---|---|
| Sag left after calibration (10 % of it) | 0.06 |
| Bearing + wheel play at the blade | 0.50 |
| Plate not level / lift tilt | 0.30 |
| Height homing + screw | 0.10 |
| Height map measurement | 0.20 |
| Likely total (root sum square) | 0.63 |
| Worst case (all at once) | 1.16 |

Blade gap is 2.0 mm, with a soft TPU edge. Worst case leaves 0.8 mm. Prints under about 5 mm tall are not raked: call Shawarma.

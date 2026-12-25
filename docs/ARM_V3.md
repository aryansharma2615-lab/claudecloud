# Farmhand v3: one arm, one rake, plates stay in the printers

> **Replaced 2026-12-25 by [ARM_1.md](ARM_1.md)** (normal six-joint arm with a gripper).

Replaces the rail robot (v1) and the pusher + tray + flex station idea. Numbers: `sim/RAKE_REPORT.md`. Viewer: `av/farmhand_v3.html`.

**One cycle:** print done -> bed cools -> camera check -> hook the door handle edge, crack it to 40 deg, go round the edge, push it open from
inside -> rake in over the print, down behind it, drag it out the front into a bin -> camera confirms the plate is empty -> door shut -> next print.

## Printer protection, in layers
1. **Permission:** no entry unless the printer is idle, the bed is cool, the bed is at its hand-off height, the head is parked, and the camera agrees.
2. **Geometry:** only the rake and the front of the arm enter. Lowest hard part stays 12 mm above the plate; the last 10 mm is soft TPU.
3. **Force limit:** motors stop at 40 N (4.1 kg) at the blade, 64 N at the door.
4. **Breakaway:** the rake is held by three balls and magnets, so a hard bump makes it let go. Magnet strength must be set on the bench.
5. **Stop:** the E-stop cuts motor power. The lift screw should hold its height without power (test it).
No design makes damage impossible. These layers keep a mistake small.

## Decisions
| D | Decision | Why |
|---|---|---|
| D256 | Plate never leaves the printer; the rake removes the print | no plate handling, gripper or flex station; same plate reused (Shawarma) |
| D257 | Fixed post in the gap right of the H2S; no rail for now | all six lanes reachable at 325 + 275 + 375 mm; post can go on a rail later for more printers (Shawarma) |
| D258 | The arm opens the door: handle edge to 40 deg, then push from inside to 100 deg | Shawarma's move; clean at every crack angle tried from 30 to 60 deg; no door motor needed |
| D259 | Shoulder + elbow = NEMA 17 with 27:1 gearbox and a belt | a sideways push at the far lane needs 18.6 N*m at the shoulder; the old 1:16 belt drive had about 4 |
| D260 | Pull the handle with the rake in line with the pull | sideways it needed 18.9 N*m at the wrist; in line 5 |
| D261 | Printers at the table's front edge, bin below it | a 60 mm print in a tray on the table blocked the door from closing (found in the viewer's collision run) |
| D262 | Drop chute inside the H2S door | about 60 mm gap between plate and door would swallow small prints |

## Not proven / not done
- Force to release a print from a cold plate: **not measured, and it decides whether raking works at all.** Same for the plate's own hold against a forward pull.
- Station sizes, handle position, H2S rear plate stops and bed heights are assumed.
- No screws, wiring drawing, firmware or rake software for v3 yet. `farm/mcp_server.py` has no arm commands.
- Taller than 110 mm (H2S) or 70 mm (Ender), or shorter than about 5 mm: a person removes it.
- Sag and strength are hand calculations. The table and foot plate were assumed rigid.

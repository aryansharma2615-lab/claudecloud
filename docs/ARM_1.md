# SP Arm 1: a real six-joint robot arm

Replaces the rake arm (docs/ARM_V3.md). One general-purpose arm on a steel stand; emptying the printers is its first job.
Viewer: `av/sp_arm1.html`. Motion: `sim/arm6.py`, `sim/arm6_cycle.py`. Parts: `cad/build_arm6.py`.

**Job:** grip the H2S door handle, crack it to 30 deg, go inside, push to 100 -> grip the print, lift 12 mm, pull it out, drop it in a bin -> push the door shut -> do the Ender.

| | Result | Source |
|---|---|---|
| Reach, shoulder to fingertips | 965 mm (38 in) | sizes below |
| Rated load | 1.5 kg; shoulder at 92 % of its all-day rating fully stretched, 62 % in the real job | hand calc, `arm6_cycle.py` |
| Push / pull while unsticking or on the door | 40 N (4 kg), worst joint 68 % of peak | same |
| Clearance | 0 hits in 1,710 poses, tightest 6.0 mm; 0 collisions in the viewer's real-shape run | `arm6_cycle.py`, viewer |
| Print spots reached | 22 of 23. Missed: back right corner of the H2S plate | `arm6_spots.json` |
| Print sizes checked | 10 mm (0.4 in) flat up to 140 x 140 x 300 mm (5.5 x 5.5 x 12 in); gripper opens 158 mm (6.2 in) | `arm6.py` |
| Tube sag | 0.86 mm stretched with 1.5 kg; joint play adds about 1.7 mm per 0.1 deg | `arm6_sag.py` |
| Cost | about C$2,350, estimates before shipping and duty; about C$1,650 of it is the six motors | viewer BOM |

## Decisions
| D | Decision | Why |
|---|---|---|
| D263 | No lift, no rail. Six joints: base, shoulder, elbow, roll, bend, roll | Shawarma: a normal arm works for other projects. Six joints put the hand anywhere at any angle |
| D264 | Gripper, not a rake | Shawarma: a rake can't get over a big print |
| D265 | Smart joint motors (motor + gears + sensor + driver in one): RobStride 04 shoulder, 03 base and elbow, 00 wrist x3 | the arm's own weight now hangs on the shoulder: 36.8 N*m stretched. No belts or printed gears to wear. They report how hard they push, which protects the printer |
| D266 | Tubes 380 + 360 mm, hand 225 mm, shoulder 240 mm above the table | screened against 23 print spots |
| D267 | Stand in FRONT of the gap between the printers, 431 mm (17 in) from their fronts | from inside the gap the upper arm hits the H2S side wall and the H2S spots failed |
| D268 | Aluminium tubes carry the bending, printed parts only at the joints; shoulder and elbow held from both sides | printed beams flex and creep |
| D269 | Power-off brake on the shoulder | without power these motors let go and the arm would drop. The elbow has no brake yet: test how slowly it sinks |
| D270 | Door shut = push outside face past the handle bar, then re-place the hand and press | at 100 deg the handle faces away from the arm |
| D271 | Elbow fork corner cut away | the viewer found the forearm tube hitting it when folded |

## Compared with existing designs (from search summaries, not hands-on)
| Arm | Uses | Takeaway |
|---|---|---|
| [PAROL6](https://github.com/PCrnjak/PAROL6-Desktop-robot-arm) | steppers + metal planetary gears, 400 mm | its designer dropped plastic gearboxes: they bend and are unreliable |
| [Faze4](https://github.com/PCrnjak/Faze4-Robotic-arm) | steppers + printed cycloidal gears | cheap, many parts |
| [reBot B601](https://www.cnx-software.com/2026/04/17/rebot-arm-b601-dm-an-open-source-61-dof-robotic-arm-for-embodied-ai-and-teleoperation-applications/) | smart joint motors, 1.5 kg | about US$1,200 to 1,500 ready made, shorter reach (650 to 767 mm, sources differ) |
| [OpenArm](https://github.com/enactic/openarm) | smart joint motors, 7 joints | same motor style at about 0.6 m reach |

## Not proven / not done
- All printer sizes, the handle and the door force are assumed. Force to release a print is not measured.
- Motor bolt patterns are placeholders until the maker's drawings are in. RobStride 00 price is a guess. Brake not chosen.
- No screws, wiring drawing, firmware or control software for this arm.
- Print strength of the hubs and the stand's bolting are not calculated.
- The arm stands where a person would stand. It needs a stop button in reach and a keep-out area while moving.

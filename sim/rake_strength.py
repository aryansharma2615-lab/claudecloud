"""Farmhand v3 strength, sag and accuracy (hand calculations; run after sim/rake_arm.py). -> sim/RAKE_REPORT.md"""
import json
import math
import os
import stiffness as S

HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, "rake_cycle.json")))
L1, L2, X, LR = C["pick"]
G, ETA = 9.81, 0.77                                    # 0.81 gearbox (datasheet class) x 0.95 belt, ASSUMED
MOTOR = 0.59 * 0.8                                     # N*m, NEMA 17 at crawling speed, 20 % off holding torque
DRIVE = {"J1 shoulder": 26.85 * 4, "J2 elbow": 26.85 * 3, "Wrist": 20}
cap = {k: MOTOR * r * (0.85 if k == "Wrist" else ETA) for k, r in DRIVE.items()}
need = {k: max([t] + [v[i] for v in C["door_torque"].values()]) for i, (k, t) in enumerate(zip(DRIVE, C["torque"]))}
# sag: tool = rake; beams as in the CAD (upper arm 2x 25x25x2 tubes + box, forearm 1x 20x20x1.5 + box)
E_P, E_A = 2.0e9, 69e9
EI1 = E_P * S.closed_box(50, 60, 3.2) + E_A * (2 * (25**4 - 21**4) / 12 + 2 * (25**2 - 21**2) * 12.5**2) * 1e-12
EI2 = E_P * S.closed_box(44, 50, 3.2) + E_A * (20**4 - 17**4) / 12 * 1e-12
EI3 = E_A * (20**4 - 17**4) / 12 * 1e-12
EIc = E_A * 42e-8
m_rake, m_hand, m_fa, m_elb, m_ua = 0.24, 0.30, 0.35, 0.95, 0.75     # kg (elbow = geared motor + bearings)
l1, l2, l3 = L1 / 1000, L2 / 1000, LR / 1000


def tip(P):
    """down-deflection of the blade (m) with everything stretched straight; P = extra kg at the blade."""
    w = P * G
    m3 = w * l3 + m_rake * G * l3 * 0.6                # moment at the wrist
    f2 = w + (m_rake + m_hand) * G
    f1 = f2 + (m_fa + m_elb) * G
    m2 = m3 + f2 * l2 + m_fa * G * l2 / 2
    m1 = m2 + f1 * l1 + m_ua * G * l1 / 2
    d3 = w * l3**3 / 3 / EI3 + m_rake * G * l3**3 / 8 / EI3
    a2 = m3 * l2 / EI2 + f2 * l2**2 / 2 / EI2; d2 = m3 * l2**2 / 2 / EI2 + f2 * l2**3 / 3 / EI2
    a1 = m2 * l1 / EI1 + f1 * l1**2 / 2 / EI1; d1 = m2 * l1**2 / 2 / EI1 + f1 * l1**3 / 3 / EI1
    ac = m1 * 0.35 / EIc                               # post bends below the carriage
    return d3 + d2 + a2 * l3 + d1 + a1 * (l2 + l3) + ac * (l1 + l2 + l3)


sag, extra1 = tip(0) * 1000, (tip(1.0) - tip(0)) * 1000
F = 40.0
side = (F * l3**3 / 3 / EI3) * 1000                    # worst case: the full push sideways on the stick
stress = F * l3 / ((20**4 - 17**4) / 12 / 10 * 1e-9) / 1e6
breakaway = 60.0
rows = [f"| {k} | {need[k]:.1f} | {cap[k]:.1f} | {need[k] / cap[k] * 100:.0f} % | {cap[k] / need[k]:.1f}x |" for k in DRIVE]
budget = [("Sag left after calibration (10 % of it)", sag * 0.1), ("Bearing + wheel play at the blade", 0.5), ("Plate not level / lift tilt", 0.3),
          ("Height homing + screw", 0.1), ("Height map measurement", 0.2)]
rss, worst = math.sqrt(sum(v * v for _, v in budget)), sum(v for _, v in budget)
txt = f"""# Farmhand v3: one fixed arm with a rake (generated: `sim/rake_arm.py`, then `sim/rake_strength.py`)

Upper arm {L1:.0f} mm, forearm {L2:.0f} mm, rake {LR:.0f} mm, post at X {X:.0f} (between the printers). **Station sizes, handle position and all
friction/magnet forces are ASSUMED until measured.** This is geometry and hand calculation, not a physical test.

## Clearance (box model, static poses)
| Lane | Smallest gap, bed excluded |
|---|---|
""" + "\n".join(f"| {k} | {v:.0f} mm |" for k, v in C["gaps"].items()) + f"""

- Door: pull the handle edge to 40 deg, go round the edge, push from inside to 100 deg, later swing it shut. All solved, one elbow side per phase.
- Every in-between move has a collision-checked path. {C['sub_poses']} extra poses checked between the solved ones: {C['sub_hits']} hits.
- Print height limit: 110 mm (H2S, bed lowered to 150), 70 mm (Ender, nozzle parked 250 above the bed).

## Joint strength (blade capped at 40 N = 4.1 kg; door start at 64 N)
| Joint | Needs N*m | Has N*m | Used | Margin |
|---|---|---|---|---|
""" + "\n".join(rows) + f"""

J1 = NEMA 17 + 27:1 planetary + 4:1 belt. J2 = same gearmotor + 3:1 belt. Wrist = NEMA 17 + 5:1 planetary + 4:1 belt.
Load on the gearbox output shafts: J1 {need['J1 shoulder'] / 4 / .95:.1f}, J2 {need['J2 elbow'] / 3 / .95:.1f} N*m. Check against the gearbox datasheet before buying.

## Sag and accuracy at the blade
- Constant droop, fully stretched: {sag:.2f} mm (beam theory). It is the same every time, so calibration removes most of it.
- Pressing the blade down with 1 kg moves it {extra1:.2f} mm.
- 40 N sideways bends the rake stick {side:.1f} mm; tube stress {stress:.0f} MPa against ~215 MPa yield (6063-T6).

| Height error | mm (ASSUMED unless computed) |
|---|---|
""" + "\n".join(f"| {k} | {v:.2f} |" for k, v in budget) + f"""
| Likely total (root sum square) | {rss:.2f} |
| Worst case (all at once) | {worst:.2f} |

Blade gap is 2.0 mm, with a soft TPU edge. Worst case leaves {2 - worst:.1f} mm. Prints under about 5 mm tall are not raked: call Shawarma.
"""
open(os.path.join(HERE, "RAKE_REPORT.md"), "w").write(txt)
print(txt)

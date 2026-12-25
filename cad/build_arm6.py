"""SP Arm 1 CAD: 6-joint arm on a steel stand, smart joint motors, two aluminium tubes, parallel gripper.

Run: python cad/build_arm6.py -> cad/out_arm1/{*.step,*.stl,asm/*.stl,assembly.json}
Frame: shoulder axis at the origin, arm stretched along +x, all joints at 0 (same as sim/arm6.py). Table top is z = -240.
Motor bodies are plain cylinders from the listed outside sizes: hole patterns must come from the maker's drawing before printing.
"""
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params  # noqa: E402
from build123d import Compound, Cylinder, Pos, Rot, export_step, export_stl  # noqa: E402
from build_parts import box, cyl  # noqa: E402
from build_rake_arm import B_fits  # noqa: E402

OUT = os.path.join(HERE, "out_arm1")
L1, L2 = 380.0, 360.0
W, PET, E3, H2 = L1 + L2, "PETG-CF", "Ender 3 S1 Pro", "Bambu H2S"
P, K = {}, {}


def cy(d, y0, y1, x=0.0, z=0.0):
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(d / 2, y1 - y0)


def cx(d, x0, x1, y=0.0, z=0.0):
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0)


def ringcut(s, f, d, r, n, a0=0.0):
    """n holes of diameter d on radius r; f(d, u, v) makes one cutter at in-plane position u, v."""
    import math
    for k in range(n):
        a = math.radians(a0 + 360 * k / n)
        s -= f(d, r * math.cos(a), r * math.sin(a))
    return s


# ---- base: motor in the bottom, two big bearings on top carry the tipping load
b = cyl(150, -172, -80) + box(-85, 85, -85, 85, -172, -162)
b -= cyl(107, -173, -114) + cyl(84, -115, -104) + cyl(100.2, -105, -79)
b = ringcut(b, lambda d, u, v: cyl(d, -173, -161, u, v), 8.4, 103, 4, 45)
b -= box(50, 90, -8, 8, -160, -146)                                    # cable slot
P["base_housing"] = (b, PET, H2, "Base housing", "Two 100 mm bearings take the tipping force, so the turning motor only has to turn.")
t = cyl(150, -78, -66) + cyl(79.9, -106, -78) + box(-60, 60, -100, -92.3, -66, 0) + box(-60, 60, 40, 56, -66, 0) + cy(120, -100, -92.3) + cy(90, 40, 56)
t += box(-60, 60, -92.3, -86, -66, -61.5) + box(-8, 8, 56, 70, -66, -48) + box(-60, 60, 34, 40, -66, -58)
t += box(-60, 60, -100, 58, -78, -66)
t -= cyl(40, -107, -65) + cy(65.2, 47, 57) + cy(56, 39, 57)
t = ringcut(t, lambda d, u, v: cy(d, -101, -92, u, v), 4.4, 50, 6)
t = ringcut(t, lambda d, u, v: cyl(d, -107, -65, u, v), 5.4, 28, 6)
P["turret"] = (t, PET, H2, "Shoulder turret", "Holds the shoulder motor on one side and a bearing on the other, so the arm is held from both sides.")
# ---- upper arm
h = cy(100, -34, 34) + box(30, 135, -34, 34, -34, 34) + cy(49.9, 34, 57)
h -= box(66, 136, -25.2, 25.2, -25.2, 25.2) + cy(20, -35, 58)
h = ringcut(h, lambda d, u, v: cy(d, -35, -14, u, v), 5.4, 36, 8)
for x in (85, 115):
    h -= cy(5.4, -40, 40, x) + cyl(5.4, -40, 40, x + 10)
P["shoulder_hub"] = (h, PET, H2, "Shoulder hub", "Bolts to the shoulder motor and clamps the upper-arm tube.")
f = box(228, 318, -34, 34, -34, 34) + box(290, L1, -62, -54.3, -40, 40) + cy(104, -62, -54.3, L1) + box(290, L1, 44, 58, -34, 34) + cy(72, 44, 58, L1)
f += box(262, 318, -62, -30, -40, 40) + box(262, 318, 30, 58, -34, 34)
f -= box(227, 300, -25.2, 25.2, -25.2, 25.2) + cy(52.2, 46, 53, L1) + cy(44, 43, 59, L1) + box(299, 303, -14, 14, -14, 14) + box(302, 330, -30, 30, -41, 41) + cy(108, -54.3, 43.9, L1)
f = ringcut(f, lambda d, u, v: cy(d, -63, -54, L1 + u, v), 4.4, 44, 6)
for x in (245, 275):
    f -= cy(5.4, -40, 40, x) + cyl(5.4, -40, 40, x + 10)
P["elbow_fork"] = (f, PET, H2, "Elbow fork", "Holds the elbow motor and its support bearing.")
# ---- forearm
g = cy(92, -7.8, 40, L1) + box(L1 + 25, L1 + 125, -28, 28, -28, 28) + cy(39.9, 40, 56, L1)
g -= box(L1 + 58, L1 + 126, -20.2, 20.2, -20.2, 20.2) + cy(16, -9, 57, L1) + cy(108, -55, -7.8, L1)
g = ringcut(g, lambda d, u, v: cy(d, -9, 12, L1 + u, v), 4.4, 32, 8)
for x in (L1 + 75, L1 + 100):
    g -= cy(4.4, -40, 40, x) + cyl(4.4, -40, 40, x + 9)
P["elbow_hub"] = (g, PET, H2, "Elbow hub", "Bolts to the elbow motor and clamps the forearm tube.")
j = box(L1 + 190, L1 + 252, -28, 28, -28, 28) + cx(68, L1 + 240, L1 + 302)
j -= box(L1 + 189, L1 + 238, -20.2, 20.2, -20.2, 20.2) + cx(57.4, L1 + 250, L1 + 303) + cx(20, L1 + 237, L1 + 251)
for x in (L1 + 205, L1 + 225):
    j -= cy(4.4, -40, 40, x)
P["forearm_end"] = (j, PET, E3, "Forearm end", "Holds the forearm-roll motor.")
# ---- wrist
y = cx(66, W - 56, W - 48) + box(W - 56, W - 48, -50, 0, -29, 29) + box(W - 56, W, -50, -44.3, -29, 29) + cy(58, -50, -44.3, W) + box(W - 48, W - 38, -44.3, -36, -20, 20)
y -= cx(16, W - 57, W - 37) + cy(58, -44.3, 7, W)
y = ringcut(y, lambda d, u, v: cx(d, W - 57, W - 47, u, v), 3.4, 20, 6)
y = ringcut(y, lambda d, u, v: cy(d, -51, -44, W + u, v), 3.4, 22, 6)
P["wrist_yoke"] = (y, PET, E3, "Wrist yoke", "Joins forearm roll to wrist bend.")
c = cy(56, 7.5, 16, W) + box(W, W + 44, 7.5, 16, -28, 28) + box(W + 37, W + 43.8, -32, 32, -32, 32)
c -= cx(30, W + 36, W + 45) + cy(14, 7, 17, W)
c = ringcut(c, lambda d, u, v: cy(d, 7, 17, W + u, v), 3.4, 20, 6)
P["wrist_carrier"] = (c, PET, E3, "Wrist carrier", "Holds the hand-roll motor.")
# ---- gripper
q = box(W + 96, W + 102, -108, 108, -28, 28) + box(W + 96, W + 140, -30, 42, 17, 22) + box(W + 96, W + 136, -108, 108, -28, -23)
q -= cyl(14, 16, 23, W + 119) + cx(12, W + 95, W + 103)
q = ringcut(q, lambda d, u, v: cx(d, W + 95, W + 103, u, v), 3.4, 20, 6)
P["gripper_body"] = (q, PET, H2, "Gripper body", "Carries the slide rail and the grip servo.")
for sd, n in ((1, "r"), (-1, "l")):
    Y = (lambda a, b_: (a, b_)) if sd > 0 else (lambda a, b_: (-b_, -a))
    a0, a1 = Y(0.5, 29)
    rk = Y(-80, 29)
    s = box(W + 115.2, W + 140, a0, a1, -22, 3) + box(W + 103, W + 140, a0, a1, -4, 3) + box(W + 131 if sd > 0 else W + 103, W + 135 if sd > 0 else W + 107, *rk, 3, 14)
    s += box(W + 131 if sd > 0 else W + 103, W + 135 if sd > 0 else W + 107, a0, a1, -4, 4)
    s += box(W + 139, W + 225, *Y(3, 12), -9, 9) + box(W + 139, W + 156, *Y(3, 24), -9, 3)
    P["finger_" + n] = (s, PET, E3, "Finger and rack, " + ("right" if sd > 0 else "left"), "The two racks share one gear, so the fingers always close evenly.")
    P["pad_" + n] = (box(W + 166, W + 230, *Y(0, 3), -9, 9) + box(W + 225, W + 230, *Y(3, 12), -9, 9), "TPU 95A", E3, "Soft finger pad", "Rubbery grip. The tip is soft too, in case it touches a plate.")
    K["slide_" + n] = (box(W + 105, W + 115, *Y(1, 28.5), -21, -10) - box(W + 101, W + 108.2, -110, 110, -20.2, -10.8), "MGN9 slide block")
P["grip_gear"] = (cyl(23.4, 4.2, 13.8, W + 119) + cyl(10, 13.8, 21, W + 119), PET, E3, "Grip gear", "Drawn as a plain disc. Teeth: module 1, 24 teeth.")
P["camera_box"] = (box(W + 102, W + 124, 46, 82, 23, 56) - box(W + 105, W + 125, 49, 79, 26, 53), "PETG", E3, "Camera box", "Looks along the fingers.")

# ---- bought / metal
FL = -990.0
K["stand"] = (box(-50, 50, -50, 50, FL + 10, -184) - box(-47, 47, -47, 47, FL, -183), "Steel stand, 100 x 100 x 3 mm tube")
K["stand_top"] = (box(-85, 85, -85, 85, -184, -172), "Steel top plate, 12 mm")
K["stand_foot"] = (box(-200, 200, -200, 200, FL, FL + 10), "Steel foot plate, bolted to the floor")
K["stand_tie"] = (box(-30, 30, 50, 235, -300, -262), "Tie bar to the table")
K["j1_motor"] = (cyl(106, -161.5, -114.5), "RobStride 03 joint motor (base turn)")
K["j1_brg_low"] = (cyl(100, -104, -94) - cyl(80, -105, -93), "6816 bearing")
K["j1_brg_top"] = (cyl(100, -92, -82) - cyl(80, -93, -81), "6816 bearing")
K["j2_motor"] = (cy(120, -92, -36), "RobStride 04 joint motor (shoulder)")
K["j2_brg"] = (cy(65, 47, 54) - cy(50, 46, 55), "6810 bearing")
K["j2_brake"] = (cy(88, 58, 96) - box(-9, 9, 55, 71, -67, -47), "Power-off brake (holds the arm when power is cut)")
K["ua_tube"] = (box(66, 299, -25, 25, -25, 25) - box(65, 300, -22, 22, -22, 22), "50 x 50 x 3 aluminium tube")
K["j3_motor"] = (cy(106, -54, -8, L1), "RobStride 03 joint motor (elbow)")
K["j3_brg"] = (cy(52, 46, 53, L1) - cy(40, 45, 54, L1), "6808 bearing")
K["fa_tube"] = (box(L1 + 58, L1 + 237, -20, 20, -20, 20) - box(L1 + 57, L1 + 238, -18, 18, -18, 18), "40 x 40 x 2 aluminium tube")
K["j4_motor"] = (cx(57, L1 + 251, L1 + 302), "RobStride 00 joint motor (forearm roll)")
K["j5_motor"] = (cy(57, -44, 7, W), "RobStride 00 joint motor (wrist bend)")
K["j6_motor"] = (cx(57, W + 44, W + 95), "RobStride 00 joint motor (hand roll)")
K["grip_rail"] = (box(W + 102, W + 108, -108, 108, -20, -11), "MGN9 slide rail, 216 mm")
K["grip_servo"] = (box(W + 106.5, W + 131.5, -12, 33, 22.2, 57), "STS3215 bus servo (grip)")
K["camera"] = (box(W + 106, W + 118, 51, 77, 28, 51), "ESP32-CAM camera board")


def main():
    os.makedirs(f"{OUT}/asm", exist_ok=True)
    parts, placed = [], {}
    for n, (s, mat, pr, lab, why) in P.items():
        export_step(s, f"{OUT}/{n}.step"); export_stl(s, f"{OUT}/{n}.stl", tolerance=0.1); export_stl(s, f"{OUT}/asm/{n}.stl", tolerance=0.2, angular_tolerance=0.3)
        bb = s.bounding_box().size; size = (bb.X, bb.Y, bb.Z)
        parts.append(dict(id=n, label=lab, kind="printed", material=mat, printer=pr, note=why, size=[round(v, 1) for v in size], valid=bool(s.is_valid), solids=len(s.solids()),
                          grams=round(s.volume / 1000 * (1.21 if "TPU" in mat else 1.27) * 0.6), fits={k: B_fits(size, v) for k, v in params.BEDS.items()}))
        placed[n] = s
    for n, (s, lab) in K.items():
        export_stl(s, f"{OUT}/asm/{n}.stl", tolerance=0.2, angular_tolerance=0.3)
        parts.append(dict(id=n, label=lab, kind="bought")); placed[n] = s
    clash = []
    for (a, sa), (c_, sc) in itertools.combinations(placed.items(), 2):
        x, y_ = sa.bounding_box(), sc.bounding_box()
        if any(getattr(x.max, k) < getattr(y_.min, k) or getattr(y_.max, k) < getattr(x.min, k) for k in "XYZ"):
            continue
        r = sa & sc
        v = 0.0 if r is None else (r.volume if hasattr(r, "volume") else sum(i.volume for i in r))
        if v > 1:
            clash.append([a, c_, round(v)])
    export_step(Compound(list(placed.values())), f"{OUT}/sp_arm1_assembly.step")
    json.dump(dict(parts=parts, clash=clash), open(f"{OUT}/assembly.json", "w"), indent=1)
    for p in parts:
        if p["kind"] == "printed":
            print(p["id"], p["size"], p["grams"], "g", "valid" if p["valid"] else "INVALID", p["solids"], "solid", p["fits"])
    print("clashes", clash)


if __name__ == "__main__":
    main()

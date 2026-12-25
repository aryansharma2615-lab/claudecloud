"""Farmhand v3 CAD: fixed post + arm + rake. Reuses the printed arm from build_parts.py at the new lengths.

Run: python cad/build_rake_arm.py -> cad/out_v3/*.step, *.stl, asm/*.stl, assembly.json, clash.json
CAD frame: J1 axis at the origin, arm stretched along +x, shoulder height z = 0, post behind at -y.
World (sim/rake_arm.py) = this frame turned 180 deg about z and moved to the post. Motors etc. are plain boxes.
"""
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params  # noqa: E402

params.L1, params.L2 = 325.0, 275.0
from build123d import Box, Compound, Cylinder, Polygon, Pos, Rot, Sphere, export_step, export_stl, extrude  # noqa: E402
import build_parts as B  # noqa: E402

L1, L2, LR = 325.0, 275.0, 375.0
ZC, DROP, TPU = -26.0, 130.0, 10.0
box, cyl = B.box, B.cyl
OUT = os.path.join(HERE, "out_v3")
os.makedirs(os.path.join(OUT, "asm"), exist_ok=True)
P, K = {}, {}                              # id -> (solid in place, material, printer, label, note)
keep = {"upper_arm_root": "Upper arm, shoulder half", "upper_arm_link": "Upper arm, elbow half", "forearm": "Forearm",
        "forearm_cover": "Forearm cover", "upper_arm_cover_root": "Upper-arm cover 1", "upper_arm_cover_link": "Upper-arm cover 2",
        "wrist_flange": "Wrist flange"}
for n, lab in keep.items():
    s, mat, pr, why, pl = B.parts[n]
    P[n] = (pl * s, mat, pr, lab, why)

# shoulder housing: old one, but the J1 motor now hangs below so a longer geared motor clears the arm
sh = box(-80, 40, -78, 32, 0, 8) + cyl(60, 0, 60) + box(-80, 40, -86, -78, -60, 60) + box(-6, 6, -78, -25, 8, 46) + box(-80, -68, -78, -20, 8, 30)
sh = B.bearing_seats(sh, B.B6806, 0, 0, 60)
for x, z in itertools.product((-65, 25), (-45, 45)):
    sh -= Pos(x, -82, z) * Rot(90, 0, 0) * Cylinder(2.75, 12)
for x in (-70, -20):
    sh -= Pos(x, -82, -29) * Rot(90, 0, 0) * Cylinder(2.0, 12)
P["shoulder_housing"] = (sh, "PETG-CF", "Bambu H2S", "Shoulder housing", "Holds the big bearing pair. The arm's weight goes into these bearings, not into a motor.")
mb = box(-80, -10, -78, -14, -34, -26) + box(-80, -10, -78, -70, -60, -34)
mb -= cyl(23, -35, -25, -45, -45)
for x, y in itertools.product((-14, 14), (-14, 14)):
    mb -= cyl(3.4, -35, -25, -45 + x, -45 + y)
for x in (-70, -20):
    mb -= Pos(x, -74, -29) * Rot(90, 0, 0) * Cylinder(2.0, 12)
P["j1_motor_bracket"] = (mb, "PETG-CF", "Bambu H2S", "Shoulder motor bracket", "Hangs the geared shoulder motor under the deck.")

# rake
W0 = L1 + L2
HZ = B.HAND_Z
rm = cyl(70, -12, HZ, W0) + box(W0 - 35, W0 + 70, -16, 16, ZC - 14, HZ - 2)
rm -= box(W0 - 28, W0 + 71, -10.2, 10.2, ZC - 10.2, ZC + 10.2)
for k in range(3):
    rm -= Pos(W0, 0, HZ) * Rot(0, 0, 120 * k) * Pos(25, 0, 0) * Cylinder(5.05, 10)
    rm -= Pos(W0, 0, HZ) * Rot(0, 0, 120 * k + 60) * Pos(25, 0, 0) * Cylinder(4.1, 6)
for x in (W0 + 45, W0 + 60):
    rm -= cyl(3.4, ZC - 20, HZ + 1, x)
P["rake_mount"] = (rm, "PETG-CF", "Bambu H2S", "Breakaway rake mount", "Three steel balls and magnets. A hard bump makes the rake let go instead of pushing on.")
zt, zb = ZC - 10, ZC - 10 - DROP
bl = box(W0 + LR - 3, W0 + LR + 3, -60, 60, zb + TPU, zt)
for y in (-35, 35):
    bl += box(W0 + LR - 17, W0 + LR - 3, y - 3, y + 3, zb + 14, zt)
bl += box(W0 + LR - 45, W0 + LR + 3, -15, 15, zt, ZC + 14) - box(W0 + LR - 46, W0 + LR + 4, -10.2, 10.2, ZC - 10.2, ZC + 10.2)
bl -= cyl(3.4, zt - 1, ZC + 20, W0 + LR - 22)
P["rake_blade"] = (bl, "PETG", "Ender 3 S1 Pro", "Rake blade", "Two ribs keep it stiff. Its corners also push and hook the door.")
P["rake_edge"] = (box(W0 + LR - 3, W0 + LR + 3, -60, 60, zb, zb + TPU), "TPU 95A", "Ender 3 S1 Pro", "Soft rubber edge", "The only thing that can ever touch a build plate.")
P["rake_nose"] = (box(W0 + LR + 3, W0 + LR + 40, -8, 8, ZC - 8, ZC + 8) + box(W0 + LR - 20, W0 + LR + 3, -8.3, 8.3, ZC - 8.3, ZC + 8.3), "TPU 95A", "Ender 3 S1 Pro", "Soft nose", "Pushes the door glass.")
CAMB = box(W0 + 8, W0 + 34, -22, 22, -66, ZC - 14.2) - box(W0 + 12, W0 + 35, -14, 14, -62, ZC - 18)
P["camera_box"] = (CAMB, "PETG", "Ender 3 S1 Pro", "Camera box", "Looks along the rake, so you see what it sees.")

# bought
b = B.bought
K["post"] = (box(0, 40, -185, -105, -420, 280), "4080 V-slot aluminium post, 700 mm")
K["post_foot"] = (box(-25, 65, -200, -100, -430, -420), "Steel foot plate, bolted through the table")
K["z_plate"] = (box(-65, 45, -92, -86, -75, 55), "Lift carriage plate + wheels")
K["z_screw"] = (cyl(8, -400, 285, -16, -125), "Lift screw (holds its height with the power off)")
K["z_motor"] = (box(-37.2, 5.2, -146.2, -103.8, 290, 338), "NEMA 17 lift motor")
K["z_motor_mount"] = (box(-40, 40, -185, -100, 281, 289) - cyl(24, 280, 290, -16, -125), "Lift motor plate")
K["j1_gearmotor"] = (box(-66, -24, -66, -24, -132, -34.2) + cyl(8, -34.2, -12, -45, -45), "NEMA 17 with 27:1 gearbox: shoulder")
K["j1_pulley_small"] = (B.gt2(16, -45, -45, -22) - cyl(8, -23, -11, -45, -45), "16-tooth pulley")
for n in ("j1_brg_bottom", "j1_brg_top", "j1_pulley_out", "ua_tube_top", "ua_tube_bot", "fa_tube", "j2_brg_bottom", "j2_brg_top", "w_brg_bottom", "w_brg_top"):
    K[n] = b[n]
K["j2_gearmotor"] = (box(L1 - 81, L1 - 39, -21, 21, 122, 218), "NEMA 17 with 27:1 gearbox: elbow")
K["w_gearmotor"] = (box(L1 - 66, L1 - 24, -21, 21, -73, 10), "NEMA 17 with 5:1 gearbox: wrist")
K["rake_tube"] = (box(W0 - 28, W0 + LR - 20, -10, 10, ZC - 10, ZC + 10) - box(W0 - 29, W0 + LR - 19, -8, 8, ZC - 8, ZC + 8), "20 x 20 x 2 aluminium tube")
K["camera"] = (box(W0 + 13, W0 + 30, -13, 13, -61, ZC - 19), "ESP32-CAM camera board")
for k in range(3):
    K[f"ball_{k}"] = (Pos(W0, 0, HZ) * Rot(0, 0, 120 * k) * Pos(25, 0, 0) * Sphere(4.95), "10 mm steel ball")

# chute lives in the printer: built in its own frame (front bottom edge at the origin)
ch = extrude(Polygon((0, 0), (0, 5), (55, 102), (55, 0), align=None), 300)
ch -= Pos(0, 0, 4) * extrude(Polygon((6, 3), (6, 7), (51, 88), (51, 3), align=None), 292)
P["chute_h2s"] = (ch, "ASA", "Bambu H2S", "Drop chute", "Fills the gap between the plate and the door, so small prints can't fall inside the printer.")


def main():
    parts, placed = [], {}
    for n, (s, mat, pr, lab, why) in P.items():
        export_step(s, f"{OUT}/{n}.step"); export_stl(s, f"{OUT}/{n}.stl", tolerance=0.1)
        export_stl(s, f"{OUT}/asm/{n}.stl", tolerance=0.2, angular_tolerance=0.3)
        bb = s.bounding_box().size
        parts.append(dict(id=n, label=lab, kind="printed", material=mat, printer=pr, note=why, size=[round(v, 1) for v in (bb.X, bb.Y, bb.Z)],
                          valid=bool(s.is_valid), grams=round(s.volume / 1000 * (1.21 if "TPU" in mat else 1.27) * 0.55), solids=len(s.solids()),
                          fits={k: B_fits((bb.X, bb.Y, bb.Z), v) for k, v in params.BEDS.items()}))
        if n != "chute_h2s":
            placed[n] = s
    for n, (s, lab) in K.items():
        export_stl(s, f"{OUT}/asm/{n}.stl", tolerance=0.2, angular_tolerance=0.3)
        parts.append(dict(id=n, label=lab, kind="bought")); placed[n] = s
    clash = []
    for (a, sa), (c, sc) in itertools.combinations(placed.items(), 2):
        x, y = sa.bounding_box(), sc.bounding_box()
        if x.max.X < y.min.X or y.max.X < x.min.X or x.max.Y < y.min.Y or y.max.Y < x.min.Y or x.max.Z < y.min.Z or y.max.Z < x.min.Z:
            continue
        try:
            v = (sa & sc).volume
        except Exception:
            v = 0.0
        if v > 1:
            clash.append([a, c, round(v)])
    export_step(Compound(list(placed.values())), f"{OUT}/farmhand_v3_assembly.step")
    json.dump(dict(parts=parts, clash=clash), open(f"{OUT}/assembly.json", "w"), indent=1)
    for p in parts:
        if p["kind"] == "printed":
            print(p["id"], p["size"], p["grams"], "g", "valid" if p["valid"] else "INVALID", p["solids"], "solid", p["fits"])
    print("clashes", clash)


def B_fits(size, bed):
    import math
    if all(a <= c for a, c in zip(sorted(size), sorted(bed))):
        return "yes"
    for d in range(0, 270, 2):                       # each of the three faces down, turned 0-90 deg
        H = size[d // 90]; L, W = sorted((v for i, v in enumerate(size) if i != d // 90), reverse=True)
        t = math.radians(d % 90)
        if H <= bed[2] and L * math.cos(t) + W * math.sin(t) <= bed[0] and L * math.sin(t) + W * math.cos(t) <= bed[1]:
            return f"diagonal {d % 90}"
    return "no"


if __name__ == "__main__":
    main()

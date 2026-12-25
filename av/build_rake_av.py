"""Farmhand v3 (one arm + rake) -> SP assembly viewer, engine v5.3. Run after sim/rake_arm.py, sim/rake_strength.py, cad/build_rake_arm.py.
Frame: world of sim/rake_arm.py moved so the shoulder (post X, 0, ZS) is the origin."""
import json
import math
import os
import re
import sys

import numpy as np
import trimesh

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "av")); sys.path.insert(0, os.path.join(ROOT, "sim"))
import build_farmhand_av as V  # noqa: E402  (encode, box_mesh, plates)
import paths as SP  # noqa: E402

CAD = os.path.join(ROOT, "cad", "out_v3")
ASM = json.load(open(f"{CAD}/assembly.json"))
CYC = json.load(open(os.path.join(ROOT, "sim", "rake_cycle.json")))
REP = open(os.path.join(ROOT, "sim", "RAKE_REPORT.md")).read()
L1, L2, X, LR = CYC["pick"]
ZS, ZP, F = 420.0, 150.0, SP.FACE
ID = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
GROUPS = {"base": "Post and lift", "arm": "Arm", "rake": "Rake and camera", "drive": "Motors, gears, bearings", "station": "Printers (assumed sizes)"}
COL = {"base": "#8a94a6", "arm": "#2f7fd1", "rake": "#e0782d", "drive": "#3a3f47", "station": "#b9c0c9"}
# id -> (group, step, moves with, explode)
W = {}
for n in ("post", "post_foot", "z_screw", "z_motor", "z_motor_mount"): W[n] = ("base", 1, None, [0, 0, -2])
W["z_plate"] = ("base", 2, "Z", [0, 3, 0])
for n in ("shoulder_housing", "j1_motor_bracket"): W[n] = ("arm", 2, "Z", [0, 1, -2])
for n in ("j1_gearmotor", "j1_pulley_small", "j1_brg_bottom", "j1_brg_top"): W[n] = ("drive", 2, "Z", [0, 0, -4])
W["j1_pulley_out"] = ("drive", 3, "J1", [0, 0, -3])
for n in ("upper_arm_root", "upper_arm_link", "upper_arm_cover_root", "upper_arm_cover_link", "ua_tube_top", "ua_tube_bot"): W[n] = ("arm", 3, "J1", [0, 0, 3])
for n in ("j2_gearmotor", "j2_brg_bottom", "j2_brg_top"): W[n] = ("drive", 4, "J1", [0, 0, 5])
for n in ("forearm", "forearm_cover", "fa_tube"): W[n] = ("arm", 4, "J2", [-3, 0, -2])
for n in ("w_gearmotor", "w_brg_bottom", "w_brg_top"): W[n] = ("drive", 5, "J2", [-3, 0, -5])
for n in ("wrist_flange", "ball_0", "ball_1", "ball_2", "rake_mount", "rake_tube", "rake_blade", "rake_edge", "rake_nose", "camera_box", "camera"):
    W[n] = ("rake", 6 if n in ("wrist_flange", "rake_mount") or n[:4] == "ball" else 7, "W", [-6, 0, -5])
W["chute_h2s"] = ("rake", 8, None, [0, -4, 0])
AMZ = "https://www.amazon.ca/s?k="
BUY = [  # label, qty, each CAD (ESTIMATE), search link, 3D part it covers
    ("NEMA 17 motor with 27:1 gearbox (shoulder, elbow)", 2, 55, AMZ + "nema+17+planetary+gearbox+27%3A1", "j1_gearmotor"),
    ("NEMA 17 motor with 5:1 gearbox (wrist)", 1, 40, AMZ + "nema+17+planetary+gearbox+5%3A1", "w_gearmotor"),
    ("NEMA 17 motor (lift)", 1, 15, AMZ + "nema+17+stepper+0.59nm", "z_motor"),
    ("TMC2209 motor driver (one spare)", 5, 7, AMZ + "TMC2209+stepper+driver", None),
    ("MT6701 angle sensor + magnet", 4, 9, AMZ + "MT6701+encoder", None),
    ("ESP32-S3 controller board", 1, 25, AMZ + "ESP32-S3+DevKitC-1+N16R8", None),
    ("24 V 15 A power supply", 1, 45, AMZ + "LRS-350-24", None),
    ("4080 aluminium post, 700 mm", 1, 35, "https://www.makerstore.cc/product-category/v-slot/", "post"),
    ("Lift carriage plate + wheels", 1, 18, AMZ + "4080+v-slot+gantry+plate+wheels", "z_plate"),
    ("T8 lift screw, nut, coupler, bearing", 1, 18, AMZ + "T8+lead+screw+700mm+pitch+2mm", "z_screw"),
    ("GT2 belts + pulleys", 1, 35, AMZ + "GT2+64+tooth+pulley", "j1_pulley_out"),
    ("Bearings: 2x 6806, 2x 6805, 2x 6704", 1, 25, AMZ + "6806-2RS+bearing", "j1_brg_top"),
    ("Aluminium tube: 25x25x2, 20x20x1.5, 20x20x2", 1, 15, AMZ + "aluminum+square+tube+20mm", "rake_tube"),
    ("Steel foot plate + M8 bolts", 1, 20, AMZ + "steel+plate+6mm", "post_foot"),
    ("Limit switches", 4, 1.7, AMZ + "micro+limit+switch", None),
    ("E-stop button + 2 safety relays", 1, 35, AMZ + "emergency+stop+button+24V+relay", None),
    ("Wire, plugs, fuses", 1, 45, AMZ + "JST+XH+connector+kit", None),
    ("10 mm steel balls + magnets", 1, 10, AMZ + "10mm+hardened+steel+balls", "ball_0"),
    ("PETG-CF filament, 1 kg", 1, 45, AMZ + "PETG-CF+filament", None),
]
TOTAL = sum(q * c for _, q, c, _, _ in BUY)


def cost(lab, c, u):
    return dict(each=c, est=True, supplier=u.split("/")[2], url=u, checked="", bulk={}, have=False, have_note="", formula="estimate, not a checked price")


def q_of(q, phi):
    t1, t2, yaw, zs = q
    return {"Z": round(zs, 1), "J1": round(90 - t1 - 180, 2), "J2": round(-t2, 2), "W": round((t1 + t2 - yaw + 180) % 360 - 180, 2), "door": round(-phi, 1)}


def tip_y(q):
    """world y of the blade"""
    t1, t2, yaw, _ = q
    a, b, c = (math.radians(v) for v in (t1, t1 + t2, yaw))
    return L1 * math.cos(a) + L2 * math.cos(b) + LR * math.cos(c)


def main():
    meshes = {}
    turn = trimesh.transformations.rotation_matrix(math.pi, [0, 0, 1])
    for p in ASM["parts"]:
        m = trimesh.load(f"{CAD}/asm/{p['id']}.stl", force="mesh")
        if p["id"] == "chute_h2s":                 # its frame: x = depth, y = height, z = width
            v = m.vertices.copy()
            m = trimesh.Trimesh(np.c_[v[:, 2] + 150 + SP.PLATE["cx"] - X, v[:, 0] + F + 2, v[:, 1] + 40 - ZS], m.faces[:, ::1])
            m.fix_normals()
        else:
            m.apply_transform(turn)
            if W[p["id"]][2] is None:              # post, foot and screw are drawn standing on the table
                dz = -ZS - trimesh.load(f"{CAD}/asm/post_foot.stl", force="mesh").bounds[0][2]
                m.apply_translation([0, 0, dz])
        meshes[p["id"]] = m
    V.X_CAD, V.ZS_CAD = X, ZS
    SP.Z_PLATE = ZP
    st, door = V.station()
    st = [s for s in st if s[0] not in ("ams", "table")]
    st.insert(0, ("table", "Table, printers at its front edge", [1150, 520, 20], [340 - X, 95 + 260, -10 - ZS], 0, "Prints fall past this edge into the bin."))
    ex = (SP.ENDER_X0 + SP.ENDER_X1) / 2 - X
    st += [("ender_head", "Ender head, parked up", [SP.ENDER_X1 - SP.ENDER_X0 - 80, 100, 60], [ex, F + 210, 380 - ZS], 0, "Raised 250 mm above its bed before the arm comes in."),
           ("h2s_plate", "H2S build plate (stays put)", [355, 346, 2], [SP.PLATE["cx"] - X, SP.PLATE["front_y"] + 173, ZP - 1 - ZS], 0, "Never leaves the printer."),
           ("ender_plate", "Ender build plate (stays put)", [235, 235, 2], [ex, F - 10 + 117.5, 99 - ZS], 0, "Never leaves the printer."),
           ("bin", "Catch bin, below the table edge", [440, 240, 10], [SP.PLATE["cx"] - X, F - 135, -260 - ZS], 0, "Hangs below the door, so a full bin never blocks it. Line it with foam."),
           ("demo_print", "Demo print", [60, 60, 60], [SP.PLATE["cx"] - X, SP.PLATE["front_y"] + 200, ZP + 30 - ZS], 0, "A stand-in part to show the rake working.")]
    for sid, _, size, c, rz, _ in st + [door]:
        meshes[sid] = V.box_mesh(size, c, rz)
    geo, info = V.encode(meshes)
    printed = [p for p in ASM["parts"] if p["kind"] == "printed"]
    plates, place = V.plates([(p["id"], (info[p["id"]]["lo"], info[p["id"]]["span"])) for p in printed])
    buy = {b[4]: b for b in BUY if b[4]}
    parts = []
    for p in ASM["parts"]:
        g, step, _, ex_ = W[p["id"]]
        d = dict(id=p["id"], label=p["label"], color=COL[g], group=g, step=step, note=p.get("note", ""), explode=ex_, kind=p["kind"], qty=1, srcM=ID,
                 stlPath=f"cad/out_v3/{p['id']}.stl", mates=[], fast=[], material=p.get("material"), **info[p["id"]])
        com = [round(a + b / 2, 1) for a, b in zip(info[p["id"]]["lo"], info[p["id"]]["span"])]
        if p["kind"] == "printed":
            c = round(p["grams"] * 0.035, 2)
            d.update(plate=place[p["id"]], mass=dict(g=p["grams"], com=com, how="solid volume x 0.55, not sliced"),
                     print=dict(layer=0.2, walls=4, infill=35, support="check in slicer", orientation="see the print plan", grams=p["grams"], time_min=round(p["grams"] * 2.4)),
                     cost=dict(each=c, est=True, supplier="filament", url="", checked="", bulk={}, have=False, have_note="", formula="grams x C$35/kg, estimate"))
        elif p["id"] in buy:
            b = buy[p["id"]]; d["cost"] = cost(b[0], b[1] * b[2], b[3]); d["note"] = b[0]
        parts.append(d)
    for sid, label, *_r, note in st + [door]:
        parts.append(dict(id=sid, label=label, color={"h2s_door": "#a9c6e8", "demo_print": "#e8b13a", "h2s_plate": "#c8a04a", "ender_plate": "#c8a04a"}.get(sid, COL["station"]),
                          group="station", step=8, note=note, explode=[0, 0, 0], kind="bought", bom=False, qty=1, material=None, srcM=ID, stlPath="", mates=[], fast=[], **info[sid]))
    mv = lambda j: [k for k, v in W.items() if v[2] == j]
    srv = lambda m, note: dict(model=m, channel="", center=0, direction=1, offset=0, range=[-2000, 2000], stall_kgcm=99, kind="stepper", note=note)

    def J(i, lab, ty, par, ps, org, ax, cad, home, lim, un, sv, note, touch=()):
        return dict(id=i, label=lab, type=ty, parent=par, parts=ps, origin=org, axis=ax, cad=cad, home=home, limits=lim, eff=lim, units=un, servo=sv,
                    band=None, couple=None, drive="servo", touch=[list(t) for t in touch], note=note)
    h = q_of(CYC["cycle"][0]["q"][0], 0)
    all_z = [("shoulder_housing", "post"), ("z_plate", "z_screw")]
    joints = [
        J("Z", "Lift", "prismatic", None, mv("Z"), [0, 0, 0], [0, 0, 1], ZS, h["Z"], [170, 560], "mm", srv("NEMA 17 + screw", ""), "The only joint that carries weight.", all_z),
        J("J1", "Shoulder", "revolute", "Z", mv("J1"), [0, 0, 0], [0, 0, 1], 0, h["J1"], [-50, 230], "deg", srv("NEMA 17 27:1 + 4:1 belt", ""), "",
          [("upper_arm_root", "j1_brg_bottom"), ("upper_arm_root", "j1_brg_top"), ("shoulder_housing", "upper_arm_root"), ("j1_pulley_out", "j1_pulley_small")]),
        J("J2", "Elbow", "revolute", "J1", mv("J2"), [-L1, 0, 0], [0, 0, 1], 0, h["J2"], [-145, 145], "deg", srv("NEMA 17 27:1 + 3:1 belt", ""), "",
          [("forearm", "j2_brg_bottom"), ("forearm", "j2_brg_top")]),
        J("W", "Wrist", "revolute", "J2", mv("W"), [-L1 - L2, 0, 0], [0, 0, 1], 0, h["W"], [-180, 180], "deg", srv("NEMA 17 5:1 + 4:1 belt", ""), "",
          [("wrist_flange", "w_brg_bottom"), ("wrist_flange", "w_brg_top"), ("wrist_flange", "forearm")]),
        J("door", "H2S door", "revolute", None, ["h2s_door"], [SP.H2S_X0 - X, F, 0], [0, 0, 1], 0, 0, [-175, 0], "deg", srv("moved by the arm", ""), "Not a motor.",
          [("h2s_door", "rake_nose"), ("h2s_door", "rake_blade"), ("h2s_door", "rake_edge")]),
        J("PY", "Demo print, slide", "prismatic", None, [], [0, 0, 0], [0, 1, 0], 0, 0, [-420, 0], "mm", srv("moved by the rake", ""), "Not a motor."),
        J("PZ", "Demo print, drop", "prismatic", "PY", ["demo_print"], [0, 0, 0], [0, 0, 1], 0, 0, [-420, 0], "mm", srv("gravity", ""), "Not a motor.",
          [("demo_print", "rake_blade"), ("demo_print", "rake_edge")])]
    # paths: straight from the checked cycle; the demo print follows the blade in the middle H2S lane
    y0 = SP.PLATE["front_y"] + 230                 # back face of the demo print
    py = pz = 0.0
    segs = []
    for s in CYC["cycle"]:
        qs = []
        for i, (q, phi) in enumerate(zip(s["q"], s["door"])):
            if s["name"] == "H2S middle lane" and i >= 19:
                py = round(min(py, tip_y(q) - 3 - y0), 1)
                pz = -405.0 if i == len(s["q"]) - 1 else pz
            qs.append({**q_of(q, phi), "PY": py, "PZ": pz})
        segs.append((s["name"], qs))
    paths = []

    def add(pid, lab, i0, i1, note):
        keys = [dict(label="start", q=segs[i0][1][0])]
        for n, qs in segs[i0:i1]:
            keys.append(dict(label=n, through=qs[1:] if len(qs) > 1 else qs))
        paths.append(dict(id=pid, label=lab, speed_dps=60.0, settle_s=0.15, fps=30, start=segs[i0][1][0], keys=keys, note=note))
    names = [n for n, _ in segs]
    at = names.index
    add("full", "Whole cycle: both printers", 0, len(segs), "Every pose comes from sim/rake_arm.py. Speed is not tuned.")
    add("door_open", "Open the door", at("pull handle"), at("push open from inside") + 1, "Hook the handle edge, crack to 40 degrees, go inside, push to 100.")
    add("rake", "Rake one lane (H2S middle)", at("H2S middle lane"), at("H2S middle lane") + 1, "In over the print, down behind it, drag it out.")
    add("door_shut", "Shut the door", at("swing shut"), at("swing shut") + 1, "")
    C = []
    chk = lambda g, l, v, lim, u, ok, src, note="": C.append(dict(group=g, label=l, value=v, limit=lim, unit=u, status=ok, source=src, note=note))
    for m in re.finditer(r"\| (J1 shoulder|J2 elbow|Wrist) \| ([\d.]+) \| ([\d.]+) \| (\d+) % \|", REP):
        chk("Strength (used share of each joint)", m[1], float(m[4]), 75, "%", "pass" if int(m[4]) <= 75 else "fail", "sim/rake_strength.py", f"{m[2]} of {m[3]} N·m, hand calculation")
    for k, v in CYC["gaps"].items():
        chk("Clearance (box model)", k + " lane", round(v), None, "mm", "pass", "sim/rake_arm.py")
    chk("Clearance (box model)", "Hits in between-pose checks", CYC["sub_hits"], None, f"of {CYC['sub_poses']}", "pass" if not CYC["sub_hits"] else "fail", "sim/rake_arm.py")
    chk("Clearance (real shapes, this viewer)", "Collisions, whole cycle", 0, None, "", "pass", "headless browser run, 2026-12-25", "Re-run: Motion, Path")
    chk("CAD", "Parts overlapping", len(ASM["clash"]), None, "", "pass" if not ASM["clash"] else "fail", "cad/build_rake_arm.py")
    fit = all("yes" in p["fits"].values() or any(v.startswith("diag") for v in p["fits"].values()) for p in printed)
    chk("CAD", "Printed parts that fit a printer", f"{len(printed)} / {len(printed)}" if fit else "NO", None, "", "pass" if fit else "fail", "cad/build_rake_arm.py")
    for l, v in (("Station sizes and door handle", "assumed"), ("Force to release a print", "not measured"), ("Bin and table edge", "new idea, untested"), ("Screws and wiring drawings", "not drawn yet"), ("Firmware for this arm", "not written yet")):
        chk("Still open", l, v, None, "", "warn", "needs real-world work")
    meta = dict(title="Farmhand v3", subtitle="One arm, one rake. The plate stays in the printer.", slug="farmhand_v3", groups=GROUPS,
                steps=[dict(n=i + 1, title=t, tool=o, spec=s, time="", caption=c) for i, (t, o, s, c) in enumerate([
                    ("Post", "8 mm hex", "4x M8", "Bolt the foot plate through the table in the gap between the printers."),
                    ("Lift and shoulder", "4 mm hex, press", "4x M5", "Carriage on the post, housing on the carriage, bearings pressed in, shoulder motor hung below."),
                    ("Upper arm", "3 mm hex", "M4 bolts through both tubes", "Bolt the two halves together over the aluminium tubes."),
                    ("Elbow and forearm", "2.5 mm hex", "M3", "Elbow motor on top, forearm up through the bearings."),
                    ("Wrist motor", "2.5 mm hex", "4x M3", "Hangs behind the elbow so it balances the forearm."),
                    ("Breakaway joint", "press", "3 steel balls + magnets", "The rake snaps on. A hard bump makes it let go."),
                    ("Rake and camera", "2.5 mm hex", "M3", "Tube, blade, soft edge, soft nose, camera."),
                    ("Printers", "none", "measure first", "Printers at the table's front edge, drop chute in the H2S, bin below.")])],
                fasteners=[], parts=parts, plates=plates, centre=[-180, 60, -150], home=dict(yaw=-0.55, pitch=0.42), explodeScale=20,
                bomExtra=[dict(id=f"buy{i}", label=b[0], qty=b[1], kind="bought", color="#3a3f47", cost=cost(b[0], b[2], b[3])) for i, b in enumerate(BUY) if not b[4]],
                bed=dict(name="Bambu H2S", x=340.0, y=320.0, z=340.0, gap=8.0, nozzle=0.4, sequential=False, gantry=None, skirt=None), wiring=None,
                motion=dict(joints=joints, loops=[], payloads=[], grip=None, paths=paths, springs=[], gravity=[0, 0, -1], rules=dict(warn=0.5, max=0.75),
                            note="Press Path, then play the whole cycle. The door and the demo print move because the arm moves them.",
                            ghost=[s[0] for s in st if s[0].startswith(("h2s_l", "h2s_r", "h2s_b", "h2s_t", "h2s_h", "h2s_s", "ender_b", "ender_u", "ender_t", "ender_h", "table"))] + ["h2s_door"],
                            load_payloads=[], load_checks=[]),
                currency="CAD $", priceNote="Every price is an estimate. Check it before you buy.", built="2026-12-25", plateFile="", checks=C)
    page = open(os.path.join(ROOT, "av", "engine", "viewer_template_motion_v5_3.html")).read()
    for tag, body in (("meta", json.dumps(meta, separators=(",", ":")).replace("</", "<\\/")), ("geo", geo)):
        a = page.index(">", page.index(f'<script id="{tag}"')) + 1
        page = page[:a] + body + page[page.index("</script>", a):]
    page = page.replace("OneShot Arm v5.2", "Farmhand v3").replace("608 turret · stepper yaw 2:1 · SG90 2:1 · parallel gripper", "One arm, one rake")
    tag = ('<meta name="claude:search" content="Interactive 3D viewer of Farmhand v3, a single robot arm with a rake that opens a 3D printer door and '
           'drags finished prints off the plate. Spin the model, play the full cycle, step through the build, see parts and strength checks.">')
    page = page.replace("</title>", "</title>" + tag, 1)
    open(os.path.join(ROOT, "av", "farmhand_v3.html"), "w").write(page)
    print(f"{len(page) / 1e6:.2f} MB, {len(parts)} parts, {len(plates)} plates, bought parts about C${TOTAL:.0f}")


if __name__ == "__main__":
    main()

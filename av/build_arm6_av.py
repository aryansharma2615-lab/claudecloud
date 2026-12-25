"""SP Arm 1 -> SP assembly viewer, engine v5.3. Run after sim/arm6_cycle.py and cad/build_arm6.py.
Frame: world of sim/arm6.py moved so the arm's turning axis is x = y = 0 and the catch bin's floor is z = 0 (dropped parts settle there)."""
import json
import os
import sys

import trimesh

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "av")); sys.path.insert(0, os.path.join(ROOT, "sim"))
import build_farmhand_av as V  # noqa: E402
import paths as SP  # noqa: E402

CAD = os.path.join(ROOT, "cad", "out_arm1")
ASM = json.load(open(f"{CAD}/assembly.json"))
CYC = json.load(open(os.path.join(ROOT, "sim", "arm6_cycle.json")))
SPOTS = json.load(open(os.path.join(ROOT, "sim", "arm6_spots.json")))
A = CYC["A"]; X, Y0, F = A["x"], A["y"], SP.FACE
FLOOR = -290.0                                     # world z of the bin floor's top
ZS, L1, W = A["h"] - FLOOR, A["l1"], A["l1"] + A["l2"]
ID = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
GROUPS = {"stand": "Steel stand", "arm": "Arm", "hand": "Gripper and camera", "drive": "Motors, brake, bearings", "station": "Printers (assumed sizes)"}
COL = {"stand": "#8a94a6", "arm": "#2f7fd1", "hand": "#e0782d", "drive": "#3a3f47", "station": "#b9c0c9"}
T = {}                                             # id -> (group, step, joint, explode)
for n in ("stand", "stand_top", "stand_foot", "stand_tie"): T[n] = ("stand", 1, None, [0, 0, -5])
T["base_housing"] = ("arm", 2, None, [0, 0, -2])
for n in ("j1_motor", "j1_brg_low", "j1_brg_top"): T[n] = ("drive", 2, None, [0, 0, -4 if n == "j1_motor" else -1])
T["turret"] = ("arm", 3, "J1", [0, 0, 0])
for n, e in (("j2_motor", -5), ("j2_brg", 4), ("j2_brake", 7)): T[n] = ("drive", 3, "J1", [0, e, 0])
T["shoulder_hub"] = ("arm", 4, "J2", [1, 0, 3])
T["ua_tube"] = ("arm", 4, "J2", [3, 0, 3]); T["elbow_fork"] = ("arm", 5, "J2", [5, 0, 3])
for n, e in (("j3_motor", -5), ("j3_brg", 4)): T[n] = ("drive", 5, "J2", [5, e, 3])
T["elbow_hub"] = ("arm", 6, "J3", [8, 0, 3]); T["fa_tube"] = ("arm", 6, "J3", [10, 0, 3]); T["forearm_end"] = ("arm", 6, "J3", [12, 0, 3])
T["j4_motor"] = ("drive", 7, "J3", [13, 0, 3])
T["wrist_yoke"] = ("arm", 7, "J4", [15, 0, 3]); T["j5_motor"] = ("drive", 7, "J4", [15, 3, 3])
T["wrist_carrier"] = ("arm", 7, "J5", [17, 4, 3]); T["j6_motor"] = ("drive", 7, "J5", [19, 0, 3])
for n in ("gripper_body", "grip_rail", "grip_servo", "camera_box", "camera"): T[n] = ("hand", 8 if n[:3] != "cam" else 9, "J6", [22, 0, 3 + (3 if n in ("grip_servo",) or n[:3] == "cam" else 0)])
T["grip_gear"] = ("hand", 8, "GG", [23, 0, 4])
for sd, e in (("r", 2), ("l", -2)):
    for n in ("finger_", "pad_", "slide_"): T[n + sd] = ("hand", 8, "G" + sd.upper(), [25, e, 3])
S_ = "https://www.seeedstudio.com/"; AMZ = "https://www.amazon.ca/s?k="
USD = 1.40                                         # ASSUMED exchange rate
BUY = [  # label, qty, each CAD (ESTIMATE), link, 3D part, note
    ("RobStride 04 joint motor (shoulder)", 1, round(320 * USD), S_ + "Robostride-04-Actuator-p-6775.html", "j2_motor", "listed US$255 to 320, before shipping and duty"),
    ("RobStride 03 joint motor (base, elbow)", 2, round(225 * USD), S_ + "Robostride-03-Actuator-p-6774.html", "j3_motor", "listed US$225, before shipping and duty"),
    ("RobStride 00 joint motor (wrist x3)", 3, 190, S_ + "catalogsearch/result/?q=robstride+00", "j4_motor", "price not found, guess"),
    ("STS3215 bus servo (grip)", 1, 35, AMZ + "STS3215+servo", "grip_servo", ""),
    ("Power-off brake, 24 V, 40 N·m class", 1, 130, AMZ + "24V+power+off+electromagnetic+brake", "j2_brake", "must be sized from a datasheet"),
    ("48 V 600 W power supply", 1, 80, AMZ + "48V+600W+power+supply", None, ""),
    ("ESP32-S3 board + CAN transceiver", 1, 30, AMZ + "ESP32-S3+CAN+transceiver", None, ""),
    ("E-stop button + safety contactor", 1, 45, AMZ + "emergency+stop+contactor+48V+DC", None, ""),
    ("6816, 6810, 6808 bearings", 1, 50, AMZ + "6816-2RS+bearing", "j1_brg_top", ""),
    ("MGN9 rail, 2 blocks", 1, 28, AMZ + "MGN9+rail+250mm+2+blocks", "grip_rail", ""),
    ("Aluminium tube 50x50x3 and 40x40x2", 1, 30, AMZ + "aluminum+square+tube+2+inch", "ua_tube", ""),
    ("Steel for the stand", 1, 90, "https://www.metalsupermarkets.com/", "stand", "you cut and weld it"),
    ("Wire, plugs, fuses, bolts, inserts", 1, 80, AMZ + "XT30+connector+kit", None, ""),
    ("PETG-CF filament, 2 kg + TPU", 1, 100, AMZ + "PETG-CF+filament", None, ""),
]
TOTAL = sum(b[1] * b[2] for b in BUY)


def cost(b, line=False):
    return dict(each=b[1] * b[2] if line else b[2], est=True, supplier=b[3].split("/")[2], url=b[3], checked="", bulk={}, have=False, have_note="", formula="estimate" + (": " + b[5] if b[5] else ", not a checked price"))


def main():
    w = lambda x, y, z: [x - X, y - Y0, z - FLOOR]
    M = {}
    for p in ASM["parts"]:
        m = trimesh.load(f"{CAD}/asm/{p['id']}.stl", force="mesh"); m.apply_translation([0, 0, ZS]); M[p["id"]] = m
    V.X_CAD, V.ZS_CAD = X, FLOOR
    SP.Z_PLATE = 150.0
    st, _ = V.station()
    st = [(i, l, sz, [c[0], c[1] - Y0, c[2]], rz, n) for i, l, sz, c, rz, n in st if i not in ("table",)]
    ecx = (SP.ENDER_X0 + SP.ENDER_X1) / 2; bx, by = CYC["bin"]; dw, ap = SP.DOOR_W, SP.H2S_AP
    st += [("table", "Table", [1300, 760, 20], w(450, 240, -10), 0, "Size assumed."),
           ("ender_head", "Ender head, parked up", [SP.ENDER_X1 - SP.ENDER_X0 - 80, 100, 60], w(ecx, F + 210, 380), 0, "Raised out of the way before the arm comes in."),
           ("h2s_plate", "H2S build plate (stays put)", [355, 346, 2], w(SP.PLATE["cx"], SP.PLATE["front_y"] + 173, 149), 0, "Never leaves the printer."),
           ("ender_plate", "Ender build plate (stays put)", [235, 235, 2], w(ecx, F - 10 + 117.5, 99), 0, "Never leaves the printer.")]
    binp = [("bin", [360, 360, 10], w(bx, by, FLOOR - 5))] + [(f"bin_{k}", sz, w(bx + dx, by + dy, -155)) for k, sz, dx, dy in
            (("a", [10, 360, 270], -175, 0), ("b", [10, 360, 270], 175, 0), ("c", [340, 10, 270], 0, -175), ("d", [340, 10, 270], 0, 175))]
    st += [(i, "Catch bin", sz, c, 0, "Any tote works. Put foam in the bottom.") for i, sz, c in binp]
    demo = {"H2S big part": "demo_h2s", "Ender part": "demo_ender"}; pos = {}
    for k, pid in demo.items():
        p = CYC["picks"][k]; pos[pid] = w(p["x"], p["y"], p["z"] + p["size"][2] / 2 + 0.3)
        st.append((pid, "Demo print, " + " x ".join(f"{v / 25.4:.1f}" for v in p["size"]) + " in", p["size"], pos[pid], 0, "Stand-in part."))
    st += [("h2s_door", "H2S door", [dw, 12, ap["z1"] - ap["z0"]], w(SP.H2S_X0 + dw / 2, F, (ap["z0"] + ap["z1"]) / 2), 0, "The arm opens and shuts it."),
           ("h2s_handle", "Door handle", [12, 12, 240], w(SP.H2S_X0 + SP.HANDLE["r"], F - 35, 300), 0, "Position assumed.")]
    for sid, _, size, c, rz, _ in st:
        M[sid] = V.box_mesh(size, c, rz)
    geo, info = V.encode(M)
    printed = [p for p in ASM["parts"] if p["kind"] == "printed"]
    plates, place = V.plates([(p["id"], (info[p["id"]]["lo"], info[p["id"]]["span"])) for p in printed])
    buy = {b[4]: b for b in BUY if b[4]}; parts = []
    for p in ASM["parts"]:
        g, step, _, ex = T[p["id"]]; i = info[p["id"]]
        d = dict(id=p["id"], label=p["label"], color=COL[g], group=g, step=step, note=p.get("note", ""), explode=ex, kind=p["kind"], qty=1, srcM=ID,
                 stlPath=f"cad/out_arm1/{p['id']}.stl", mates=[], fast=[], material=p.get("material"), **i)
        if p["kind"] == "printed":
            c = round(p["grams"] * 0.045, 2)
            d.update(plate=place[p["id"]], mass=dict(g=p["grams"], com=[round(a + b / 2, 1) for a, b in zip(i["lo"], i["span"])], how="solid volume x 0.6, not sliced"),
                     print=dict(layer=0.2, walls=5, infill=40, support="check in slicer", orientation="see the print plan", grams=p["grams"], time_min=round(p["grams"] * 2.4)),
                     cost=dict(each=c, est=True, supplier="filament", url="", checked="", bulk={}, have=False, have_note="", formula="grams x C$45/kg, estimate"))
        elif p["id"] in buy:
            d["cost"] = cost(buy[p["id"]], True); d["note"] = f"{buy[p['id']][1]} x {buy[p['id']][0]}"
        parts.append(d)
    sc = {"h2s_door": "#a9c6e8", "h2s_handle": "#5b6675", "demo_h2s": "#e8b13a", "demo_ender": "#e8b13a", "h2s_plate": "#c8a04a", "ender_plate": "#c8a04a"}
    for sid, lab, *_r, note in st:
        parts.append(dict(id=sid, label=lab, color=sc.get(sid, COL["station"]), group="station", step=10, note=note, explode=[0, 0, 0], kind="bought", bom=False, qty=1, material=None, srcM=ID, stlPath="", mates=[], fast=[], **info[sid]))
    mv = lambda j: [k for k, v in T.items() if v[2] == j]
    srv = lambda m: dict(model=m, channel="", center=0, direction=1, offset=0, range=[-2000, 2000], stall_kgcm=99, kind="stepper", note="")
    home = CYC["segs"][0]["q"][0]

    def J(i, lab, ty, par, org, ax, h, lim, mdl, note="", touch=(), ps=None, couple=None):
        return dict(id=i, label=lab, type=ty, parent=par, parts=ps or mv(i), origin=org, axis=ax, cad=0, home=h, limits=lim, eff=lim, units="deg" if ty == "revolute" else "mm",
                    servo=None if couple else srv(mdl), band=None, couple=couple, drive="coupled" if couple else "servo", touch=[list(t) for t in touch], note=note)
    grips = [(a + s, b) for a in ("finger_", "pad_") for s in "rl" for b in ("h2s_handle", "h2s_door", "demo_h2s", "demo_ender")]
    joints = [
        J("J1", "Base turn", "revolute", None, [0, 0, ZS], [0, 0, 1], home[0], [-180, 180], "RobStride 03", "", [("turret", "j1_brg_low"), ("turret", "j1_brg_top"), ("turret", "base_housing"), ("turret", "j1_motor")]),
        J("J2", "Shoulder", "revolute", "J1", [0, 0, ZS], [0, -1, 0], home[1], [-10, 135], "RobStride 04", "", [("shoulder_hub", "j2_brg"), ("shoulder_hub", "j2_brake"), ("shoulder_hub", "turret"), ("shoulder_hub", "j2_motor")]),
        J("J3", "Elbow", "revolute", "J2", [L1, 0, ZS], [0, -1, 0], home[2], [-138, 20], "RobStride 03", "", [("elbow_hub", "j3_brg"), ("elbow_hub", "elbow_fork"), ("elbow_hub", "j3_motor")]),
        J("J4", "Forearm roll", "revolute", "J3", [W, 0, ZS], [1, 0, 0], home[3], [-180, 180], "RobStride 00", "", [("wrist_yoke", "j4_motor"), ("wrist_yoke", "forearm_end")]),
        J("J5", "Wrist bend", "revolute", "J4", [W, 0, ZS], [0, 1, 0], home[4], [-110, 110], "RobStride 00", "", [("wrist_carrier", "j5_motor"), ("wrist_carrier", "wrist_yoke")]),
        J("J6", "Hand roll", "revolute", "J5", [W, 0, ZS], [1, 0, 0], home[5], [-360, 360], "RobStride 00", "", [("gripper_body", "j6_motor")] + grips + [("bin", "demo_h2s"), ("bin", "demo_ender")]),
        J("GR", "Grip (half opening)", "prismatic", "J6", [W, 0, ZS], [0, 1, 0], 30.5, [0, 79], "STS3215", "Both fingers move together.", [("finger_r", "finger_l"), ("pad_r", "pad_l"), ("slide_r", "grip_rail"), ("slide_l", "grip_rail"), ("finger_r", "grip_gear"), ("finger_l", "grip_gear")]),
        J("GL", "Left finger", "prismatic", "J6", [W, 0, ZS], [0, -1, 0], 30.5, [0, 79], "", "", (), None, dict(joint="GR", ratio=1.0, mesh=["finger_r", "finger_l"], eta=0.9)),
        J("GG", "Grip gear", "revolute", "J6", [W + 119, 0, ZS], [0, 0, 1], -145.6, [-400, 400], "", "", (), None, dict(joint="GR", ratio=-4.7746, mesh=["grip_gear", "finger_r"], eta=0.9)),
        J("door", "H2S door", "revolute", None, [SP.H2S_X0 - X, F - Y0, 0], [0, 0, 1], 0, [-175, 0], "moved by the arm", "Not a motor.", [("h2s_door", "h2s_left")], ["h2s_door", "h2s_handle"])]
    keys, names = [], [s["name"] for s in CYC["segs"]]
    for s in CYC["segs"]:
        qs = [{**{f"J{k + 1}": round(v, 2) for k, v in enumerate(q)}, "door": -d, "GR": round(s["grip"] / 2, 1)} for q, d in zip(s["q"], s["door"])]
        keys.append(qs)

    def path(pid, lab, a, b, note, pay=None):
        i0, i1 = names.index(a), names.index(b); ks = []
        for i in range(i0, i1 + 1):
            n, qs = names[i], keys[i]; held = CYC["segs"][i]["part"]
            if pay and held:                       # the fingers already sit on the part: don't command a width
                qs = [{k: v for k, v in q.items() if k != "GR"} for q in qs]
            if pay and n.endswith("lift and pull out"):
                ks.append(dict(label="grip", grip="close"))
            ks.append(dict(label=n.split(": ")[-1], through=qs[1:] if len(qs) > 1 else qs))
            if pay and n.endswith("drop in bin"):
                ks.append(dict(label="let go", grip="open"))
        d = dict(id=pid, label=lab, speed_dps=70.0, settle_s=0.3, fps=20, start=keys[i0][0], keys=ks, note=note)
        if pay:
            d["payload"] = dict(part=pay, start=dict(pos=[round(v, 2) for v in pos[pay]], yaw_deg=0))
        return d
    paths = [path("full", "Whole job: door, big print, bin, door", "home", "fold back again", "Opens the door, lifts a 10 inch tall print out, bins it, shuts the door.", "demo_h2s"),
             path("door_open", "Open the door", "home", "push open from inside", "Grip the handle, crack it to 30 degrees, go inside, push to 100."),
             path("pick_h2s", "Pick a big print from the H2S", "fold back", "H2S big part: drop in bin", "Grips it around the middle.", "demo_h2s"),
             path("pick_ender", "Pick a print from the Ender", "fold back again", "back home", "", "demo_ender"),
             path("door_shut", "Shut the door", "swing shut", "press shut", "Pushes it, shifts its hand once, presses it closed.")]
    C = []
    chk = lambda g, l, v, lim, u, ok, src, note="": C.append(dict(group=g, label=l, value=v, limit=lim, unit=u, status=ok, source=src, note=note))
    JN = ("Base turn", "Shoulder", "Elbow", "Forearm roll", "Wrist bend", "Hand roll")
    for row in CYC["loads"]:
        k = max(range(6), key=lambda i: row["Nm"][i] / row["limit"][i]); pc = round(100 * row["Nm"][k] / row["limit"][k])
        chk("Strength (hardest-worked joint)", row["name"] + ": " + JN[k], pc, 85, "%", "pass" if pc <= 85 else "warn", "sim/arm6_cycle.py", f"{row['Nm'][k]} of {row['limit'][k]:.0f} N·m")
    chk("Clearance (box model)", "Hits in the whole cycle", CYC["hits"], None, f"of {CYC['poses']}", "pass" if not CYC["hits"] else "fail", "sim/arm6_cycle.py")
    chk("Clearance (box model)", "Tightest gap", round(CYC["gap"], 1), None, "mm", "pass" if CYC["gap"] >= 5 else "warn", "sim/arm6_cycle.py")
    chk("Clearance (box model)", "Print spots it can reach", f"{SPOTS['ok']} / {SPOTS['n']}", None, "", "pass" if SPOTS["ok"] == SPOTS["n"] else "warn", "sim/arm6.py", "Missed: back right corner of the H2S plate" if SPOTS["ok"] < SPOTS["n"] else "")
    rv = os.path.join(ROOT, "sim", "arm6_viewer_check.json")
    if os.path.exists(rv):
        v = json.load(open(rv)); chk("Clearance (real shapes, this viewer)", "Collisions, all paths", v["events"], None, "", "pass" if not v["events"] else "fail", "headless browser run", v.get("note", ""))
    sag = json.load(open(os.path.join(ROOT, "sim", "arm6_sag.json")))
    chk("Accuracy", "Tube sag, fully stretched, 1.5 kg", sag["total_mm"], None, "mm", "pass", "sim/arm6_sag.py", "Aluminium tubes only. Joint play not included.")
    chk("CAD", "Parts overlapping", len(ASM["clash"]), None, "", "pass" if not ASM["clash"] else "fail", "cad/build_arm6.py")
    nf = sum(p["fits"]["Ender 3 S1 Pro"] == "yes" for p in printed)
    chk("CAD", "Printed parts that fit the Ender", f"{nf} / {len(printed)}", None, "", "pass" if nf == len(printed) else "warn", "cad/build_arm6.py")
    for l, v in (("Station sizes and door handle", "assumed"), ("Motor bolt patterns", "from maker's drawing"), ("Force to release a print", "not measured"), ("Brake size", "not chosen"), ("Screws and wiring drawings", "not drawn yet"), ("Control software", "not written yet")):
        chk("Still open", l, v, None, "", "warn", "needs real-world work")
    steps = [("Steel stand", "welder, drill", "bolt to floor and table", "Cut, weld and bolt down the stand. The arm would tip a loose one."),
             ("Base", "press, 4 mm hex", "M8 bolts", "Turning motor up into the housing, two big bearings on top."),
             ("Shoulder", "4 mm hex", "M4, M5", "Turret into the bearings, shoulder motor on one side, bearing and brake on the other."),
             ("Upper arm", "4 mm hex", "M5 through the tube", "Hub onto the motor, tube into the hub."),
             ("Elbow", "3 mm hex", "M4", "Fork onto the tube, elbow motor and bearing in the fork."),
             ("Forearm", "3 mm hex", "M4 through the tube", "Hub, tube, forearm end."),
             ("Wrist", "2.5 mm hex", "M3", "Three small motors: roll, bend, roll."),
             ("Gripper", "2.5 mm hex", "M3", "Rail, two fingers, one gear, one servo."),
             ("Camera", "2 mm hex", "M2.5", "Looks along the fingers."),
             ("Printers", "tape measure", "measure first", "Arm stands in front of the gap between the printers, bin on its right.")]
    ghost = [s[0] for s in st if s[0].startswith(("h2s_l", "h2s_r", "h2s_b", "h2s_t", "h2s_h", "h2s_s", "ender_b", "ender_u", "ender_t", "ender_h", "ams", "bin_")) and s[0] != "h2s_handle"] + ["h2s_door"]
    meta = dict(title="SP Arm 1", subtitle="A real six-joint robot arm. First job: emptying 3D printers.", slug="sp_arm1", groups=GROUPS,
                steps=[dict(n=i + 1, title=t, tool=o, spec=s, time="", caption=c) for i, (t, o, s, c) in enumerate(steps)], fasteners=[], parts=parts, plates=plates,
                centre=[60, 200, 420], home=dict(yaw=-0.55, pitch=0.35), explodeScale=16,
                bomExtra=[dict(id=f"buy{i}", label=b[0], qty=b[1], kind="bought", color="#3a3f47", cost=cost(b)) for i, b in enumerate(BUY) if not b[4]],
                bed=dict(name="Bambu H2S", x=340.0, y=320.0, z=340.0, gap=8.0, nozzle=0.4, sequential=False, gantry=None, skirt=None), wiring=None,
                motion=dict(joints=joints, loops=[], payloads=[dict(part="demo_ender", carrier="J6")],
                            grip=None, paths=paths, springs=[], gravity=[0, 0, -1], rules=dict(warn=0.5, max=0.75), note="Press Path and play the whole job.", ghost=ghost, load_payloads=[], load_checks=[]),
                currency="CAD $", priceNote="Every price is an estimate before shipping and duty.", built="2026-12-25", plateFile="", checks=C)
    meta["motion"]["grip"] = dict(joint="GR", payload="demo_ender", carrier="J6", payload_shift=[round(a - b, 2) for a, b in zip((W + 199, 0, ZS), pos["demo_ender"])], open=79, closed=0, mu=0.6, preload_max=3, fixed_parts=[], note="Soft pads, both fingers move together.")
    page = open(os.path.join(ROOT, "av", "engine", "viewer_template_motion_v5_3.html")).read()
    for tag, body in (("meta", json.dumps(meta, separators=(",", ":")).replace("</", "<\\/")), ("geo", geo)):
        a = page.index(">", page.index(f'<script id="{tag}"')) + 1
        page = page[:a] + body + page[page.index("</script>", a):]
    page = page.replace("OneShot Arm v5.2", "SP Arm 1").replace("608 turret · stepper yaw 2:1 · SG90 2:1 · parallel gripper", "Six joints, one gripper")
    tag = ('<meta name="claude:search" content="Interactive 3D viewer of SP Arm 1, a six-joint robot arm with a gripper that opens a 3D printer door and '
           'lifts finished prints into a bin. Spin the model, play the job, step through the build, see parts, cost and strength checks.">')
    page = page.replace("</title>", "</title>" + tag, 1)
    open(os.path.join(ROOT, "av", "sp_arm1.html"), "w").write(page)
    print(f"{len(page) / 1e6:.2f} MB, {len(parts)} parts, {len(plates)} plates, bought about C${TOTAL}, printed {sum(p['grams'] for p in printed)} g")


if __name__ == "__main__":
    main()

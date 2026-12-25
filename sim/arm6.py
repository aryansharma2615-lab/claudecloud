"""SP Arm 1: a normal 6-joint arm with a gripper, no lift and no rail. Reach, collision and joint-load study at the printers.

Run: python sim/arm6.py --size   (which arm length works)      python sim/arm6.py   (whole cycle -> arm6_cycle.json)
Joints: J1 base turn, J2 shoulder, J3 elbow, J4 forearm roll, J5 wrist bend, J6 hand roll; hand x = forward, y = finger opening.
Station sizes ASSUMED (sim/paths.py). Collision = sampled boxes; loads = gravity + push force through the arm's geometry.
"""
import functools
import itertools
import json
import math
import os
import sys
from multiprocessing import Pool

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")          # one thread per worker, or the workers fight
import numpy as np
import paths as P

A = dict(l1=380.0, l2=360.0, tool=225.0, x=400.0, y=-330.0, h=240.0)     # shoulder height h above the table
CLEAR, ZP = 8.0, 150.0
P.Z_PLATE = ZP
E = P.ENDER_SHEET
LIM = [(-179, 179), (-10, 135), (-138, 20), (-180, 180), (-110, 110), (-360, 360)]
# kg at a point (link, share of its length or mm). Motor weights from product pages, the rest ASSUMED until sliced:
# upper arm tube + ends, elbow motor (RobStride 03) + fork, forearm tube, J4, J5 (RobStride 00) + brackets, J6, gripper
MASS = [("upper", 0.5, 1.0), ("upper", 1.0, 1.25), ("fore", 0.5, 0.45), ("fore", 0.72, 0.42), ("fore", 1.0, 0.45), ("tool", 65.0, 0.38), ("tool", 125.0, 0.55)]
RATED, PEAK = np.array([20, 40, 20, 5, 5, 5.0]), np.array([60, 120, 60, 14, 14, 14.0])      # N*m, RS03, RS04, RS03, 3x RS00


def rot(ax, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[ax])


def frames(q):
    R1 = rot("z", q[0]); s = np.array([A["x"], A["y"], A["h"]])
    R2 = R1 @ rot("y", -q[1]); e = s + R2[:, 0] * A["l1"]
    R3 = R2 @ rot("y", -q[2]); w = e + R3[:, 0] * A["l2"]
    R4 = R3 @ rot("x", q[3]); R5 = R4 @ rot("y", q[4]); R6 = R5 @ rot("x", q[5])
    return dict(s=s, e=e, w=w, R1=R1, R2=R2, R3=R3, R4=R4, R5=R5, R6=R6, tip=w + R6[:, 0] * A["tool"])


def hand(yaw, tilt, roll=0.0):
    """yaw: heading from +y toward +x; tilt: degrees the fingers point down."""
    return rot("z", 90 - yaw) @ rot("y", tilt) @ rot("x", roll)


def ik(p, R):
    w = np.asarray(p, float) - R[:, 0] * A["tool"]
    d = w - [A["x"], A["y"], A["h"]]
    r, L = math.hypot(d[0], d[1]), np.linalg.norm(d)
    if L > A["l1"] + A["l2"] - 12 or r < 60:
        return []
    c3 = (L * L - A["l1"]**2 - A["l2"]**2) / (2 * A["l1"] * A["l2"])
    if abs(c3) > 1:
        return []
    q1 = math.degrees(math.atan2(d[1], d[0])); q3 = -math.degrees(math.acos(c3))
    q2 = math.degrees(math.atan2(d[2], r) + math.atan2(A["l2"] * math.sin(math.radians(-q3)), A["l1"] + A["l2"] * c3))
    M = (rot("z", q1) @ rot("y", -(q2 + q3))).T @ R
    out = []
    q5 = math.degrees(math.acos(np.clip(M[0, 0], -1, 1)))
    for sg in (1, -1):
        if q5 < 0.5:
            q4, q6 = 0.0, math.degrees(math.atan2(M[2, 1], M[1, 1]))
        else:
            q4 = math.degrees(math.atan2(sg * M[1, 0], -sg * M[2, 0])); q6 = math.degrees(math.atan2(sg * M[0, 1], sg * M[0, 2]))
        q = np.array([q1, q2, q3, q4, sg * q5, q6])
        if all(lo <= v <= hi for v, (lo, hi) in zip(q, LIM)):
            out.append(q)
    return out


def _grid(lo, hi, step=22.0):
    ax = [np.linspace(a, b, max(2, int(math.ceil((b - a) / step)) + 1)) for a, b in zip(lo, hi)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    return g[np.any((np.abs(g - lo) < 1e-6) | (np.abs(g - hi) < 1e-6), axis=1)]


def _parts():
    a, b = A["l1"], A["l2"]
    return {"shoulder": ("s", "R1", _grid((-66, -100, -64), (66, 100, 64))), "upper arm": ("s", "R2", _grid((-66, -36, -36), (a - 50, 36, 36))),
            "elbow": ("e", "R2", _grid((-60, -62, -58), (58, 62, 58))), "elbow ribs": ("e", "R2", _grid((-120, -62, -40), (-60, 62, 40))), "forearm": ("e", "R3", _grid((50, -36, -36), (b - 40, 36, 36))),
            "wrist": ("w", "R4", _grid((-56, -50, -36), (40, 50, 36), 17)), "hand roll motor": ("w", "R6", _grid((36, -34, -34), (96, 34, 34), 17)),
            "gripper body": ("w", "R6", _grid((96, -108, -28), (142, 108, 58)))}


PARTS = _parts()


@functools.lru_cache(None)
def _held(part):
    w, d, h, gh, tilt = part
    return _grid((-d / 2, -w / 2, -gh), (d / 2, w / 2, h - gh), 25) @ rot("y", tilt)        # part corners in the hand's frame


@functools.lru_cache(None)
def _finger(grip):
    return np.vstack([_grid((142, lo, -9), (A["tool"] + 6, lo + 12, 9), 12) for lo in (grip / 2, -grip / 2 - 12)])


def points(q, grip=0.0, part=None):
    """grip = finger gap in mm. part = (width, depth, height, grip height above its base, hand tilt when gripped), rigid in the hand."""
    f = frames(q)
    pts = {n: f[o] + g @ f[R].T for n, (o, R, g) in PARTS.items()}
    pts["fingers"] = f["w"] + _finger(grip) @ f["R6"].T
    if part:
        pts["held part"] = f["tip"] + _held(part) @ f["R6"].T
    return pts


def world(door=0.0, bin_=True):
    x, y = A["x"], A["y"]
    o = P.h2s_obstacles(None) + P.door_boxes(door)
    a = math.radians(door); hr, hs = P.HANDLE["r"], 35.0           # handle bar, 35 mm off the door's middle (ASSUMED)
    hx, hy = P.H2S_HINGE[0] + hr * math.cos(a) - hs * math.sin(a), P.H2S_HINGE[1] - hr * math.sin(a) - hs * math.cos(a)
    o.append(P.box(hx - 6, hx + 6, hy - 6, hy + 6, 180, 420, "door handle"))
    zg = E["z"] + 250
    o += [b for b in P.ender_obstacles() if "gantry" not in b[6]]
    o += [P.box(P.ENDER_X0 + 40, P.ENDER_X1 - 40, P.FACE + 140, P.FACE + 260, zg, zg + 90, "Ender parked head"),
          P.box(-200, 1100, -140, 620, -60, 0, "table"), P.box(x - 85, x + 85, y - 85, y + 85, -740, A["h"] - 78, "own base")]
    if bin_:                                             # on the arm's right, below table height
        x0, x1, y0, y1 = x + 230, x + 590, -520, -160
        o += [P.box(x0, x1, y0, y0 + 10, -300, -20, "bin"), P.box(x0, x1, y1 - 10, y1, -300, -20, "bin"),
              P.box(x0, x0 + 10, y0, y1, -300, -20, "bin"), P.box(x1 - 10, x1, y0, y1, -300, -20, "bin")]
    return np.array([b[:6] for b in o], float), [b[6] for b in o]


def hit(pts, W, skip=None, clear=CLEAR):
    B, names = W
    skip, worst = {("upper arm", "own base"): None, ("shoulder", "own base"): None, **(skip or {})}, 1e9    # shoulder joint; its range is limited by J2 instead
    for part, p in pts.items():
        g = np.maximum(B[None, :, 0::2] - p[:, None], p[:, None] - B[None, :, 1::2]).max(2).min(0)
        for n, v in zip(names, g):
            lim = skip.get((part, n), skip.get((part, "*"), clear))
            if lim is None:
                continue
            if v < lim:
                return f"{part} hits {n}", v
            if lim == clear:
                worst = min(worst, v)
    return "", worst


def self_hit(q):
    f = frames(q)
    if f["w"][2] < 45:
        return "wrist too low"
    ang = 180 + q[2]
    return "elbow folded" if ang < 42 else ""


def load(q, payload=0.0, force=(0, 0, 0)):
    """N*m on each joint: gravity of links + payload + an outside force on the fingertips."""
    f = frames(q)
    L = [(f["s"], f["R1"][:, 2]), (f["s"], f["R1"][:, 1]), (f["e"], f["R1"][:, 1]), (f["w"], f["R3"][:, 0]), (f["w"], f["R4"][:, 1]), (f["w"], f["R6"][:, 0])]
    Fs = [(f["tip"], np.array([0, 0, -9.81 * payload]) + force, 9)]
    for ln, k, m in MASS:
        p = {"upper": f["s"] + (f["e"] - f["s"]) * k, "fore": f["e"] + (f["w"] - f["e"]) * k, "tool": f["w"] + f["R6"][:, 0] * k}[ln]
        Fs.append((p, np.array([0, 0, -9.81 * m]), {"upper": 1, "fore": 2, "tool": 4}[ln]))
    return np.array([abs(sum(np.cross(p - o, F) @ ax for p, F, up in Fs if up >= j)) / 1000 for j, (o, ax) in enumerate(L)])


def near(cands, q):
    return min(cands, key=lambda c: np.max(np.abs(c - q))) if cands else None


def line(a, b, R, W, q0, grip, part, skip, n=8, yaw=None, tilt=0):
    """Hand move a->b; with yaw=(from, to) the hand also turns, late when leaving / early when entering. Returns list of q or (None, why)."""
    out, q, gap = [], q0, 1e9
    for i in range(n + 1):
        p = np.asarray(a, float) + (np.asarray(b, float) - a) * i / n
        if yaw:
            R = hand(yaw[0] + (yaw[1] - yaw[0]) * i / n, tilt)
        c = [k for k in ik(p, R) if not self_hit(k)]
        k = c and (near(c, q) if q is not None else c[0])
        if q is None and len(c) > 1:
            k = min(c, key=lambda v: abs(v[3]))
        if k is None or not len(c) or (q is not None and np.max(np.abs(k - q)) > 50):
            return None, "out of reach" if not len(c) else "wrist flip", 0
        why, g = hit(points(k, grip, part), W, skip)
        if why:
            return None, why, 0
        gap = min(gap, g); out.append(k); q = k
    return out, "", gap


def pick(printer, cx, cy, size, X=None):
    """Try hand tilts and headings until one gives a clean way in, grip, 12 mm lift and way out (hand turning as it leaves)."""
    w, d, h = size
    zp = ZP if printer == "H2S" else E["z"]
    front = P.FACE if printer == "H2S" else E["front_y"]
    W = world(100.0 if printer == "H2S" else 0.0)
    W2 = (np.vstack([W[0], [[cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, zp, zp + h]]]), W[1] + ["the print"])
    sk = {("fingers", printer + " bed"): 2.0, ("held part", printer + " bed"): None}
    sk_in = {**sk, ("fingers", "the print"): None, ("gripper body", "the print"): 3.0}
    why_all, best, grip, up = {}, None, w + 16, np.array([0, 0, 12.0])
    side = -1 if cx < A["x"] else 1                      # the hand turns away from the arm's own side as it leaves
    mid = P.PLATE["cx"] if printer == "H2S" else E["cx"]
    for tilt in (0, 15, 30, 45, 60, 75):
        t = math.radians(tilt)
        low = 6 * math.sin(t) + 9 * math.cos(t); gh = max(h * 0.5, low + 4)              # fingertips stay 4 mm off the bed
        if gh - low > h - 5:
            continue                                                                 # less than 5 mm of finger on the part
        for yaw in (0, 20 * side, 40 * side, 60 * side, -20 * side, 10 * side, 30 * side, 50 * side):
            R = hand(yaw, tilt); p = np.array([cx, cy, zp + gh])
            q_at = [k for k in ik(p, R) if not self_hit(k)]
            if not q_at:
                why_all["out of reach"] = why_all.get("out of reach", 0) + 1
                continue
            why, g0 = hit(points(q_at[0], w, (w, d, h, gh, tilt)), W, sk)
            if why:
                why_all[why] = why_all.get(why, 0) + 1
                continue
            for q0, y1, ox in itertools.product(q_at, (yaw, yaw + 25 * side, yaw + 50 * side, 80 * side), (cx, (cx + mid) / 2 - 40 * side, mid - 80 * side)):
                out = np.array([ox, front - math.hypot(w, d) / 2 - 25, zp + gh + 12 + (40 if printer == "H2S" else 60)])
                b, why, g2 = line(p, p + up, R, W, q0, w, (w, d, h, gh, tilt), sk, 1)
                if b:
                    c, why, g3 = line(p + up, out, R, W, b[-1], w, (w, d, h, gh, tilt), sk, 10, (yaw, y1), tilt)
                    if c:
                        a, why, g1 = line(p, out - up, R, W2, q0, grip, None, sk_in, 10, (yaw, y1), tilt)
                        if a:
                            gap = min(g1, g2, g3); L = np.max([load(q, 1.5) for q in b + c], 0)
                            if best is None or gap > best["gap"]:
                                best = dict(tilt=tilt, yaw=yaw, yaw_out=y1, gap=gap, into=a[::-1], lift=b, out=c, load=L, part=(w, d, h, gh, tilt), grip=grip)
                            if gap > 12:
                                return best, ""
                why_all[why] = why_all.get(why, 0) + 1
    return best, "" if best else max(why_all, key=why_all.get)


JOBS = [("H2S", P.PLATE["cx"] + dx, P.PLATE["front_y"] + dy, (40, 40, 30)) for dx in (-140, 0, 140) for dy in (35, 173, 310)] + \
       [("Ender", E["cx"] + dx, E["front_y"] + dy, (40, 40, 30)) for dx in (-85, 0, 85) for dy in (35, 117, 200)] + \
       [("H2S", P.PLATE["cx"], P.PLATE["front_y"] + 150, (140, 140, h)) for h in (150, 250, 300)] + [("H2S", P.PLATE["cx"], P.PLATE["front_y"] + 173, (60, 60, 10))] + [("Ender", E["cx"], E["front_y"] + 100, (120, 120, 180))]


def _size(a):
    (l1, l2, h, x, y), j = a
    A.update(l1=l1, l2=l2, h=h, x=x, y=y); PARTS.update(_parts())
    r, why = pick(*j)
    return a[0], j, (r and round(r["gap"]), r and r["tilt"], why)


HARD = [JOBS[i] for i in (0, 2, 4, 6, 7, 9, 11, 15, 17, 20, 21, 22)]          # corners, far edges and the big parts


def screen(cf, jobs, budget=50):
    """Run in parallel, print whatever finished inside the time budget and say what did not."""
    import time
    t0, res = time.time(), {}
    with Pool(os.cpu_count()) as pool:
        work = [(c, j) for j in jobs for c in cf]
        it = pool.imap_unordered(_size, work)
        try:
            for _ in work:
                c, j, v = it.next(timeout=max(0.1, budget - (time.time() - t0)))
                res.setdefault(c, []).append((j, v))
        except Exception as e:
            print("TIME BUDGET HIT:", type(e).__name__)
        pool.terminate()
    for c, r in sorted(res.items(), key=lambda kv: -sum(v[0] is not None for _, v in kv[1])):
        ok = [v[0] for _, v in r if v[0] is not None]
        if len(jobs) == len(JOBS) and len(r) == len(jobs):
            json.dump(dict(config=c, ok=len(ok), n=len(r), gap=min(ok or [0]), missed=[list(j) for j, v in r if v[0] is None]),
                      open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arm6_spots.json"), "w"))
        print(c, f"{len(ok)} ok of {len(r)} run ({len(jobs)} wanted), min gap {min(ok or [0])}",
              [(j[0], round(j[1]), round(j[2]), j[3][2], v[2]) for j, v in r if v[0] is None])


if __name__ == "__main__" and "--size" in sys.argv:
    screen([(380, 360, h, x, y) for h in (240,) for x in (340, 400) for y in (-260, -330)], HARD)
if __name__ == "__main__" and "--one" in sys.argv:
    screen([tuple(float(v) for v in sys.argv[sys.argv.index("--one") + 1].split(","))], JOBS)

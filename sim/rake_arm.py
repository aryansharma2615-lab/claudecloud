"""Farmhand v3: one arm on a fixed post right of the H2S. The plate never moves; a slim rake drags prints out the front,
and the rake's nose also opens and closes the door (hook the handle edge, crack it, go inside, push).

Run: python sim/rake_arm.py [--sweep] -> sim/RAKE_REPORT.md. Station sizes are ASSUMED (sim/paths.py) until measured.
Rake job per lane: enter ABOVE the print, drop behind it, drag it out the front, lift clear (one elbow side per lane).
Door job: shortest smooth path over (hand yaw, elbow side, contact radius) for each door angle.
Static pose checks against boxes; joint torque = force x lever arm at every drag / door pose.
"""
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
import paths as P

F_CAP, F_DOOR = 40.0, 64.0        # N at the blade (software cap); N for the door magnet (FarmLoop's opener figure, unmeasured)
ZC = 26.0                         # stick centre line below the shoulder height
DROP, STICK, NOSE = 130.0, 20.0, 40.0   # stick underside -> blade tip; tube size; nose beyond the blade
GAP, OVER, CLEAR = 2.0, 8.0, 8.0
DOOR_OPEN, CRACK = 100, 40        # degrees
P.ZS_MIN, P.ZS_MAX = 170.0, 560.0
E, ZP_H = P.ENDER_SHEET, 150.0    # H2S bed lowered to 150 for the job
P.Z_PLATE = ZP_H
P.COLUMN.update(y0=105, y1=185)                # 4080 post, 40 wide x 80 deep, standing in the 100 mm printer gap
PRINT_H = {"H2S": 110.0, "Ender": 70.0}
LANES = {"H2S": [P.PLATE["cx"] + d for d in (-110, 0, 110)], "Ender": [E["cx"] + d for d in (-58, 0, 58)]}


def boxes(obs):
    return np.array([b[:6] for b in obs], float), [b[6] for b in obs]


def h2s(phi):
    return P.h2s_obstacles(None) + (P.door_boxes(phi) if phi is not None else [])


def ender():
    """paths.py parks the gantry only 140 above the sheet; the printer can lift its nozzle 250 above it."""
    zg = E["z"] + 250
    return [b for b in P.ender_obstacles() if "gantry" not in b[6]] + [
        P.box(P.ENDER_X0 + 40, P.ENDER_X1 - 40, P.FACE + 140, P.FACE + 260, zg, zg + 90, "Ender parked head")]


def own(X, zs):
    """The robot's own post, shoulder housing and J1 motor (they do not turn with the arm), and the H2S chute."""
    return [P.column_box(X), P.box(X - 40, X + 80, 78, 92, zs - 75, zs + 60, "own housing"), P.box(X - 32, X + 32, -32, 80, zs - 34, zs + 60, "own housing"),
            P.box(X + 22, X + 68, 22, 68, zs - 132, zs + 8, "own J1 motor"),
            P.box(P.PLATE["cx"] - 150, P.PLATE["cx"] + 150, P.FACE + 2, P.FACE + 57, 40, ZP_H - 8, "chute")]


SKIP = {("upper arm", "own Z column"): None, ("upper arm", "own housing"): None, ("forearm", "own housing"): 0.5}


def seg(p, q, hw, z0, z1, s0, step=14.0):
    d = np.subtract(q, p); L = np.hypot(*d); u = d / L; n = np.array([-u[1], u[0]])
    s = np.arange(s0, L + step, step).clip(max=L)
    S, W, Z = np.meshgrid(s, (-hw, 0, hw), (z0, (z0 + z1) / 2, z1), indexing="ij")
    xy = np.asarray(p)[None] + S.ravel()[:, None] * u + W.ravel()[:, None] * n
    return np.c_[xy, Z.ravel()]


def robot(X, zs, sol, wx, wy, yaw, lr):
    """dict part -> points. yaw: direction the rake points, degrees from +y toward +x."""
    j, e, w = P.fk(X, *sol)
    a = math.radians(yaw); f = np.array([math.sin(a), math.cos(a)])
    at = lambda s: np.array([wx, wy]) + f * s
    zc = zs - ZC
    r = {"upper arm": seg(j, e, P.UA["hw"], zs + P.UA["z0"], zs + P.UA["z1"], -P.UA["tail"]),
         "forearm": seg(e, w, P.FA["hw"], zs + P.FA["z0"], zs + P.FA["z1"], -P.FA["tail"]),
         "hand": seg(at(-35), at(35), 35, zs - 66, zs - 4, 0),
         "stick": seg(at(30), at(lr), 10, zc - 10, zc + 10, 0),
         "blade": seg(at(lr - 3), at(lr + 3), 60, zc - 10 - DROP, zc - 10, 0, 6.0),
         "ribs": seg(at(lr - 18), at(lr - 3), 40, zc - 10 - DROP + 12, zc - 10, 0, 8.0),
         "J2 motor": seg(np.add(j, np.subtract(e, j) * (1 - 82 / P.L1)), np.add(j, np.subtract(e, j) * (1 - 38 / P.L1)), 22, zs + 122, zs + 222, 0),
         "wrist motor": seg(np.add(e, np.subtract(e, w) * (23 / P.L2)), np.add(e, np.subtract(e, w) * (67 / P.L2)), 22, zs - 76, zs + 10, 0),
         "nose": seg(at(lr), at(lr + NOSE), 8, zc - 8, zc + 8, 0)}
    n = np.array([f[1], -f[0]])                        # fill the blade's face
    b = r["blade"]; r["blade"] = np.vstack([b] + [b + np.r_[n * k, 0] for k in (-30, 30)])
    r["blade"] = r["blade"][np.abs((r["blade"][:, :2] - at(lr)) @ n) <= 60.5]
    return r


def hit(parts, B, names, skip, clear=CLEAR, own_=None):
    """(first collision or '', smallest gap)"""
    if own_ is not None:
        b, n = boxes(own(*own_)); B = np.vstack([B, b]); names = names + n
    worst = 1e9
    for part, p in parts.items():
        g = np.maximum(B[None, :, 0::2] - p[:, None], p[:, None] - B[None, :, 1::2]).max(2).min(0)
        for i, v in enumerate(g):
            lim = skip.get((part, names[i]), clear)
            if lim is None:
                continue
            if v < lim:
                return f"{part} hits {names[i]}", v
            if lim == clear:
                worst = min(worst, v)
    return "", worst


def solve(X, wx, wy, el, yaw):
    if math.hypot(wx - X, wy) > P.L1 + P.L2 - 15:
        return None, "out of reach"
    s = P.ik(X, wx, wy, el)
    if s is None:
        return None, "out of reach"
    if abs(s[0] % 360 - 180) > 140 or abs(s[1]) > 145:
        return None, f"joint limit J1 {abs(s[0] % 360 - 180):.0f} J2 {s[1]:.0f}"
    if abs((yaw - s[0] - s[1] + 180) % 360 - 180) > 165:
        return None, "wrist limit"
    return s, ""


def torque(X, sol, wx, wy, pts, force, d=(0.0, 1.0)):
    j, e, _ = P.fk(X, *sol)
    return [max(force * abs((p[0] - o[0]) * d[1] - (p[1] - o[1]) * d[0]) for p in pts) / 1000 for o in (j, e, (wx, wy))]


def lane(X, lr, pr, bx, el):
    if pr == "H2S":
        back, front, z, obs = P.PLATE["front_y"] + P.PLATE["d"] + 6, P.FACE - 45, ZP_H, h2s(DOOR_OPEN) + ender()
    else:
        back, front, z, obs = E["front_y"] + E["d"] + 6, E["front_y"] - 30, E["z"], ender() + h2s(0)
    B, names = boxes(obs + P.table_obstacles())
    hi, lo, n = z + PRINT_H[pr] + OVER, z + GAP, 14
    st = [("in", front - 60 + (back - front + 60) * i / n, hi) for i in range(n + 1)]
    st += [("down", back, hi + (lo - hi) * i / 4) for i in range(1, 5)]
    st += [("drag", back + (front - back) * i / n, lo) for i in range(1, n + 1)] + [("up", front, hi)]
    skip = {**SKIP, ("blade", pr + " bed"): 0.5}
    worst, tq, traj = 1e9, [0, 0, 0], []
    for ph, by, tip in st:
        zs, wx, wy = tip + DROP + 10 + ZC, bx, by - lr
        sol, why = solve(X, wx, wy, el, 0)
        if sol is None or not P.ZS_MIN <= zs <= P.ZS_MAX:
            return False, 0, tq, f"{ph}: {why or f'height {zs:.0f}'}", []
        why, g = hit(robot(X, zs, sol, wx, wy, 0, lr), B, names, skip, own_=(X, zs))
        if why:
            return False, 0, tq, f"{ph}: {why}", []
        worst = min(worst, g); traj.append((zs, *sol, 0))
        if ph == "drag":
            tq = [max(a, b) for a, b in zip(tq, torque(X, sol, wx, wy, [(bx - 40, by), (bx + 40, by)], F_CAP))]
    return True, worst, tq, "", traj


def door(X, lr, trace=False, only=None, reach_in=(-45, -30)):
    """Shortest path over door angles; contact = nose, or a soft corner of the T-shaped blade.
    Returns {phase: (ok, stuck angle)} and, with trace, the poses."""
    zs, out = P.HANDLE["z"] + ZC + 60, {}                # blade straddles the handle height
    skip = {**SKIP, ("nose", "H2S door"): -8.0, ("blade", "H2S door"): -8.0, ("ribs", "H2S door"): 6.0, ("stick", "H2S door"): 3.0}
    hx, hy = P.H2S_HINGE
    TIPS = [(lr + NOSE - 8, 0.0), (lr, 58.0), (lr, -58.0)]

    def options(phi, radii, off):
        B, names = boxes(h2s(phi) + ender() + P.table_obstacles())
        o, a = {}, math.radians(phi)
        for r in radii:
            tx = hx + r * math.cos(a) - off * math.sin(a); ty = hy - r * math.sin(a) - off * math.cos(a)
            for yaw in range(-180, 180, 15):
                c, sn = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                for ti, (al, sd) in enumerate(TIPS):
                    wx, wy = tx - sn * al - c * sd, ty - c * al + sn * sd
                    for el in (1, -1):
                        sol, _ = solve(X, wx, wy, el, yaw)
                        if sol and not hit(robot(X, zs, sol, wx, wy, yaw, lr), B, names, skip, own_=(X, zs))[0]:
                            o[(r, yaw, el, ti)] = (sol, torque(X, sol, wx, wy, [(tx, ty)], F_DOOR if phi == 0 else 15.0, (-math.sin(a), -math.cos(a))))
        return o

    ang = lambda u: abs((u + 180) % 360 - 180)
    near = lambda k, v, q, w: k[2:] == q[2:] and abs(k[0] - q[0]) <= 80 and ang(k[1] - q[1]) <= 45 and all(ang(v[0][i] - w[0][i]) < 50 for i in (0, 1))
    HR = P.HANDLE["r"]
    for name, seq in {"pull handle": [(p, [HR], 22.0) for p in range(0, CRACK + 1, 10)],
                      "push open from inside": [(p, range(160, 461, 30), -16.0) for p in range(CRACK, DOOR_OPEN + 1, 5)],
                      "swing shut": [(p, range(160, 461, 30), 16.0) for p in range(DOOR_OPEN, -1, -5)]}.items():
        if only and name != only:
            continue
        layers, stuck = [], None
        for phi, radii, off in seq:
            o = options(phi, radii, off)
            new = {}
            for k, v in o.items():                       # cost = worst joint torque so far, then total joint travel
                load = max(v[1][0] / 39, v[1][1] / 29, v[1][2] / 9.0)      # share of each joint used (rake_strength.py)
                if not layers:
                    if name != "push open from inside" or reach_in[0] <= k[1] <= reach_in[1]:
                        new[k] = (v, None, load, 0.0)
                    continue
                c = [(max(load, w[2]), w[3] + sum(ang(v[0][i] - w[0][0][i]) for i in (0, 1)), q) for q, w in layers[-1].items() if near(k, v, q, w[0])]
                if c:
                    m = min(c, key=lambda t: t[:2]); new[k] = (v, m[2], m[0], m[1])
            if not new:
                stuck = phi
                break
            layers.append(new)
        path, tqs = [], []
        if not stuck and trace:
            k = min(layers[-1], key=lambda q: layers[-1][q][2:])
            for (phi, _, _), L in zip(reversed(seq), reversed(layers)):
                path.insert(0, (phi, k, zs, L[k][0][0])); tqs.append(L[k][0][1]); k = L[k][1]
        out[name] = (stuck is None, stuck, path, tqs)
    return out


def test(cfg):
    l1, l2, X, lr = cfg
    P.L1, P.L2 = float(l1), float(l2)
    out = {f"{pr} {'left middle right'.split()[i]}": max((lane(X, lr, pr, bx, el) + (el,) for el in (1, -1)), key=lambda q: (q[0], q[1]))
           for pr, xs in LANES.items() for i, bx in enumerate(xs)}
    return cfg, out, door(X, lr) if all(v[0] for v in out.values()) or "--door" in sys.argv else None


PICK = (325, 275, 460.0, 375.0)          # upper arm, forearm, post X, rake length


def connect(X, lr, qa, qb, phi, seed, tries=2500):
    """RRT-connect in (J1, J2, hand yaw, height). Every 4 degrees / 10 mm of motion is collision checked."""
    rng = np.random.default_rng(seed)
    B, names = boxes(h2s(phi) + ender() + P.table_obstacles())
    W = np.array([1, 1, .6, .4])
    lo, hi = np.array([-320, -145, -400, P.ZS_MIN]), np.array([-40, 145, 400, 540])

    def free(q, touch=False):
        t1, t2, yaw, zs = q
        if abs(t2) > 145 or abs(t1 % 360 - 180) > 140 or not P.ZS_MIN <= zs <= P.ZS_MAX or abs(yaw - t1 - t2) > 165:
            return False
        _, _, w = P.fk(X, t1, t2)
        sk = {**SKIP}
        if touch:                                    # leaving or reaching a contact pose
            sk.update({("nose", "H2S door"): -8.0, ("blade", "H2S door"): -8.0, ("ribs", "H2S door"): 6.0, ("stick", "H2S door"): 3.0})
        return not hit(robot(X, zs, (t1, t2), w[0], w[1], yaw, lr), B, names, sk, own_=(X, zs))[0]

    def edge(a, b, near_end=None):
        n = max(1, int(np.ceil(np.max(np.abs(b - a) / [4, 4, 4, 10]))))
        return all(free(a + (b - a) * i / n, near_end is not None and np.max(np.abs(a + (b - a) * i / n - near_end) / [1, 1, 1, 2]) < 14) for i in range(1, n + 1))

    trees = [[(qa, -1)], [(qb, -1)]]
    ends = [qa, qb]
    for it in range(tries):
        k = it % 2
        goal = trees[1 - k][-1][0] if it % 5 == 0 else rng.uniform(lo, hi)
        T = trees[k]
        for side, tgt in ((k, goal), (1 - k, None)):
            T = trees[side]
            tgt = trees[k][-1][0] if tgt is None else tgt
            grew = False
            while True:
                A = np.array([t[0] for t in T]); i = int(np.argmin((((A - tgt) * W) ** 2).sum(1)))
                d = tgt - A[i]; L = np.max(np.abs(d) / [15, 15, 20, 40])
                q = tgt if L <= 1 else A[i] + d / L
                if not edge(A[i], q, ends[side]):
                    break
                T.append((q, i)); grew = True
                if L <= 1:
                    if side != k:
                        def back(T):
                            o, i = [], len(T) - 1
                            while i >= 0:
                                o.append(T[i][0]); i = T[i][1]
                            return o
                        pa = back(trees[0])[::-1] + back(trees[1])
                        for _ in range(60):          # shortcut
                            if len(pa) < 3:
                                break
                            i, j = sorted(rng.choice(len(pa), 2, replace=False))
                            if j - i > 1 and edge(pa[i], pa[j]):
                                pa = pa[:i + 1] + pa[j:]
                        return pa
                    break
            if not grew:
                break
    return None


def _connect(a):
    return a[0], connect(*a[1:])


def _door(a):
    return door(*a)


def cycle(cfg, d):
    """One whole H2S job: open door, rake three lanes, shut door; then the Ender. Returns [(name, door, [q])]."""
    P.L1, P.L2, X, lr = float(cfg[0]), float(cfg[1]), cfg[2], cfg[3]
    norm = lambda t1, t2, yaw: ((t1 % 360) - 360, t2, yaw)

    def q(zs, sol, yaw):
        t1, t2, yaw = norm(*sol, yaw)
        rel = (yaw - t1 - t2 + 180) % 360 - 180
        return np.array([t1, t2, t1 + t2 + rel, zs])
    work = [(n, [(p[0], q(p[2], p[3], p[1][1])) for p in v[2]]) for n, v in d.items()]
    lanes = []
    for pr, xs in LANES.items():
        for i, bx in enumerate(xs):
            r = max((lane(X, lr, pr, bx, el) for el in (1, -1)), key=lambda t: (t[0], t[1]))
            lanes.append((f"{pr} {'left middle right'.split()[i]} lane", [(DOOR_OPEN if pr == "H2S" else 0, q(t[0], t[1:3], t[3])) for t in r[4]]))
    home = np.array([-300.0, 20.0, -340.0, 420.0])
    order = [("home", [(0, home)])] + work[:2] + lanes[:3] + work[2:] + lanes[3:] + [("home", [(0, home)])]
    jobs = [(i, X, lr, order[i][1][-1][1], order[i + 1][1][0][1], order[i][1][-1][0], 1) for i in range(len(order) - 1)]
    with Pool(4) as pool:
        links = dict(pool.imap_unordered(_connect, jobs))
    return order, links


if __name__ == "__main__":
    import json
    if "--sweep" in sys.argv:
        cfgs = [(a, b, float(X), float(lr)) for a, b in ((325, 275), (350, 300), (375, 325), (400, 350)) for X in (440, 455, 470) for lr in (350, 400, 450)]
        with Pool(4) as pool:
            R = pool.map(test, cfgs, chunksize=1)
        for c, o, d in R:
            print(c, sum(v[0] for v in o.values()), "/6", {k: v[0] for k, v in d.items()} if d else "", {k: v[3] for k, v in o.items() if not v[0]})
        sys.exit()
    P.L1, P.L2 = map(float, PICK[:2])
    o = {f"{pr} {'left middle right'.split()[i]}": max((lane(PICK[2], PICK[3], pr, bx, el) + (el,) for el in (1, -1)), key=lambda q: (q[0], q[1]))
         for pr, xs in LANES.items() for i, bx in enumerate(xs)}
    with Pool(3) as pool:
        d = {k: v for r in pool.map(_door, [(PICK[2], PICK[3], True, n) for n in ("pull handle", "push open from inside", "swing shut")], chunksize=1) for k, v in r.items()}
    T = [max(v[2][k] for v in o.values()) for k in range(3)]
    print(PICK, {k: (v[0], round(v[1]), v[3]) for k, v in o.items()}, "Nm", [round(t, 1) for t in T], {k: v[:2] for k, v in d.items()})
    order, links = cycle(PICK, d)
    for i, p in sorted(links.items()):
        print(f"{order[i][0]} -> {order[i + 1][0]}:", "NO PATH" if p is None else f"ok, {len(p)} waypoints")
    bad, n_sub, dq = [], 0, [0.0, 0.0]
    for n, qs in order:                              # between the solved poses: 4 sub-steps, door moving with the arm
        pr = "Ender" if "Ender" in n else "H2S"
        for (a0, q0), (a1, q1) in zip(qs, qs[1:]):
            for k in range(1, 4):
                f = k / 4; qq = q0 + (q1 - q0) * f; phi = a0 + (a1 - a0) * f
                B, names = boxes(h2s(phi) + ender() + P.table_obstacles())
                _, _, w = P.fk(PICK[2], qq[0], qq[1])
                sk = {**SKIP, ("blade", pr + " bed"): 0.5}
                if "lane" not in n:
                    sk.update({("nose", "H2S door"): -14.0, ("blade", "H2S door"): -14.0, ("ribs", "H2S door"): -5.0, ("stick", "H2S door"): 0.0})
                h = hit(robot(PICK[2], qq[3], qq[:2], w[0], w[1], qq[2], PICK[3]), B, names, sk, 5.0, (PICK[2], qq[3]))
                n_sub += 1
                if h[0]:
                    bad.append((n, round(phi, 1), h[0], round(float(h[1]), 1)))
    print("between-pose check:", n_sub, "poses,", len(bad), "hits", bad[:8])
    td = {k: [round(max(t), 1) for t in zip(*v[3])] for k, v in d.items()}
    print("door torque J1/J2/W", td)
    out = []
    for i, (n, qs) in enumerate(order):
        out.append(dict(name=n, door=[a for a, _ in qs], q=[list(map(float, b)) for _, b in qs]))
        if i < len(order) - 1 and links[i] is not None:
            out.append(dict(name="move", door=[qs[-1][0]] * len(links[i]), q=[list(map(float, b)) for b in links[i]]))
    json.dump(dict(pick=PICK, torque=T, door_torque=td, sub_poses=n_sub, sub_hits=len(bad), gaps={k: v[1] for k, v in o.items()}, cycle=out), open(os.path.join(os.path.dirname(__file__), "rake_cycle.json"), "w"))

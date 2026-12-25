"""SP Arm 1, whole cycle: open the H2S door, pick prints, drop them in the bin, shut the door, do the Ender. -> arm6_cycle.json, ARM6_REPORT.md
Every move between solved poses gets its own collision-free path (RRT-connect) and is re-checked in small steps. Station sizes ASSUMED."""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
import arm6 as M
import paths as P

HX, HY = P.H2S_HINGE
HAND_STAND = 35.0                       # handle bar this far off the door's middle (ASSUMED)
HOME = np.array([150.0, 95, -130, 0, 35, 0])
BIN = (M.A["x"] + 410, -340.0)


def on_door(phi, r, off):
    """Point r along the door from the hinge, off mm outside (+) or inside (-) its middle."""
    a = math.radians(phi)
    return np.array([HX + r * math.cos(a) - off * math.sin(a), HY - r * math.sin(a) - off * math.cos(a)])


def door_seq(kind):
    """Dynamic programming: one joint pose per door angle, smallest total joint travel, no jumps over 45 deg."""
    skip = {("fingers", "H2S door"): 2.0}
    pull = kind == "pull handle"
    if pull:
        skip[("fingers", "door handle")] = None
        phis, off, rs, grip = range(0, 31, 5), HAND_STAND, [210, 300, 390], 16.0                  # here r = height of the grip on the handle bar
    elif kind == "push open from inside":
        phis, off, rs, grip = range(30, 101, 5), -28.0, [250, 330, 400, 440], 0.0
    else:
        phis, off, rs, grip = range(100, 34, -5) if kind == "swing shut" else range(35, -1, -5), 28.0, [k * 10 + r for k in (470, 130) for r in (340, 400, 440)], 0.0      # above or below the bar
    layers = []
    for phi in phis:
        W = M.world(phi); lay = []
        for r in rs:
            z = r if pull else P.HANDLE["z"]
            if r > 1000:
                z = 470 if r > 4000 else 130
            xy = on_door(phi, P.HANDLE["r"] if pull else r - z * 10 if r > 1000 else r, off)
            for yaw in range(-180, 180, 10 if pull else 15):
                if pull and abs((yaw + phi + 180) % 360 - 180) > 60:       # fingers must face the handle
                    continue
                for tilt, roll in ((-20, 0), (10, 0), (35, 0), (60, 0), (10, 180), (35, 180)) if pull else ((-20, 0), (10, 0), (35, 0), (60, 0)):
                    for q in M.ik([*xy, z], M.hand(yaw, tilt, roll)):
                        if M.self_hit(q) or M.hit(M.points(q, grip), W, skip)[0]:
                            continue
                        lay.append((q, r))
        if not lay:
            return kind, None, f"no pose at door {phi}"
        layers.append(lay)
    cost = [np.zeros(len(layers[0]))]; back = []
    for a, b in zip(layers, layers[1:]):
        Qa, Qb = np.array([q for q, _ in a]), np.array([q for q, _ in b])
        d = np.abs(Qb[:, None] - Qa[None]); d[..., 5] = np.abs((Qb[:, None, 5] - Qa[None, :, 5] + 180) % 360 - 180)      # hand roll can wrap
        dr = np.abs(np.array([r for _, r in b])[:, None] - np.array([r for _, r in a])[None])
        c = cost[-1][None] + d.sum(2) + np.where(d.max(2) > 45, 1e6, 0) + np.where(dr > 85, 1e6, dr * 0.5)
        back.append(c.argmin(1)); cost.append(c.min(1))
        if cost[-1].min() > 1e6:
            return kind, None, f"breaks after door {phis[len(back) - 1]} deg: {len(a)} -> {len(b)} poses, best jump {d.max(2).min():.0f} deg"
    i = int(cost[-1].argmin())
    if cost[-1][i] > 1e6:
        return kind, None, "no smooth sequence"
    seq = [i]
    for b in reversed(back):
        seq.append(int(b[seq[-1]]))
    seq = seq[::-1]
    qs = [layers[k][i][0].copy() for k, i in enumerate(seq)]
    for u, v in zip(qs, qs[1:]):
        v[5] = u[5] + (v[5] - u[5] + 180) % 360 - 180
    return kind, dict(q=[q.tolist() for q in qs], door=list(phis), grip=grip), ""


def free(q, W, grip, part, skip):
    return all(lo <= v <= hi for v, (lo, hi) in zip(q, M.LIM)) and not M.self_hit(q) and not M.hit(M.points(q, grip, part), W, skip)[0]


def edge(a, b, W, grip, part, skip, step=2.5):
    n = max(1, int(np.max(np.abs(b - a)) / step))
    return all(free(a + (b - a) * k / n, W, grip, part, skip) for k in range(1, n + 1))


def rrt(job):
    """RRT-connect in joint space, then shortcutting. job = (name, qa, qb, door, grip, part, skip)"""
    name, a, b, phi, grip, part, skip = job
    a, b = np.array(a, float), np.array(b, float)
    W = M.world(phi); t0 = time.time()
    for nm, q in (("start", a), ("end", b)):
        if not free(q, W, grip, part, skip):
            return name, None, f"{nm} blocked: {M.self_hit(q) or M.hit(M.points(q, grip, part), W, skip)[0]}"
    if edge(a, b, W, grip, part, skip):
        return name, [a.tolist(), b.tolist()], ""
    lo, hi = np.array(M.LIM, float).T
    for seed in range(20):
        rng = np.random.default_rng(seed)
        T = [([a], [-1]), ([b], [-1])]; sw = 0
        while time.time() - t0 < 40 and len(T[0][0]) + len(T[1][0]) < 3000:
            t = rng.uniform(lo, hi) if rng.random() < 0.6 else np.clip((a if sw else b) + rng.normal(0, 40, 6), lo, hi)
            def grow(tree, tgt, greedy):
                Q, par = tree
                i = int(np.argmin(np.abs(np.array(Q) - tgt).max(1)))
                while True:
                    d = tgt - Q[i]; m = np.abs(d).max()
                    q = tgt if m <= 14 else Q[i] + d / m * 14
                    if not edge(Q[i], q, W, grip, part, skip, 3.0):
                        return i, False
                    Q.append(q); par.append(i); i = len(Q) - 1
                    if m <= 14:
                        return i, True
                    if not greedy:
                        return i, False
            i, _ = grow(T[sw], t, False)
            j, ok = grow(T[1 - sw], T[sw][0][i], True)
            if ok:
                def chain(tree, k):
                    out = []
                    while k >= 0:
                        out.append(tree[0][k]); k = tree[1][k]
                    return out
                p1, p2 = chain(T[sw], i)[::-1], chain(T[1 - sw], j)
                path = p1 + p2[1:]
                if sw:
                    path = path[::-1]
                for _ in range(120):
                    if len(path) < 3:
                        break
                    u, v = sorted(rng.choice(len(path), 2, replace=False))
                    if v - u > 1 and edge(path[u], path[v], W, grip, part, skip):
                        path = path[:u + 1] + path[v:]
                return name, [q.tolist() for q in path], ""
            sw = 1 - sw
        if time.time() - t0 > 40:
            break
    return name, None, "no path in 40 s"


def _solve(a):
    if a[0] == "door":
        return a[1], door_seq(a[1])
    return a[1], M.pick(*a[2])


def recheck(seg):
    """Steps of 1.5 deg: smallest gap, any hit, and the hardest-worked joints (gravity + what it holds)."""
    name, Q, D, G, part, skip = seg
    worst, hits, n, L = 1e9, [], 0, np.zeros(6)
    pay = part[5] if part and len(part) > 5 else 0
    pt = tuple(part[:5]) if part else None
    for k in range(len(Q) - 1):
        a, b = np.array(Q[k]), np.array(Q[k + 1])
        m = max(1, int(np.max(np.abs(b - a)) / 1.5), int(abs(D[k + 1] - D[k]) / 1.5))
        for i in range(m + 1):
            t = i / m; q = a + (b - a) * t; n += 1
            why, g = M.hit(M.points(q, G, pt), M.world(D[k] + (D[k + 1] - D[k]) * t), {k_: (v and v / 4) for k_, v in skip.items()}, clear=2.0)      # touching the door is the job; going into it is not
            if why or M.self_hit(q):
                hits.append(f"{name}: {why or M.self_hit(q)}")
            else:
                worst = min(worst, g)
            L = np.maximum(L, M.load(q, pay))
    return name, worst, hits, n, L


PICKS = {"H2S big part": ("H2S", P.PLATE["cx"], P.PLATE["front_y"] + 150, (140, 140, 250)), "H2S small part": ("H2S", P.PLATE["cx"] - 100, P.PLATE["front_y"] + 230, (40, 40, 30)),
         "Ender part": ("Ender", M.E["cx"], M.E["front_y"] + 100, (60, 60, 80))}
KG = {"H2S big part": 1.5, "H2S small part": 0.05, "Ender part": 0.3}

if __name__ == "__main__":
    t0 = time.time(); pool = Pool(os.cpu_count())
    kinds = ("pull handle", "push open from inside", "swing shut", "press shut")
    res = dict(pool.map(_solve, [("door", k) for k in kinds] + [("pick", n, j) for n, j in PICKS.items()], chunksize=1))
    door = {k: res[k][1] for k in kinds}
    for k in kinds:
        print(k, "ok" if door[k] else res[k][2])
    for n in PICKS:
        b, why = res[n]
        print(n, b and (round(b["gap"]), "tilt", b["tilt"], "yaw", b["yaw"], "load", b["load"].round(1).tolist()), why)
    print("solve s", round(time.time() - t0))
    if not all(door.values()) or not all(res[n][0] for n in PICKS):
        sys.exit("not solved")
    # stage list: (name, poses, door angles, grip, part, skip) with gaps to be filled by rrt
    dsk = {("fingers", "H2S door"): 1.5}
    st = [("home", [HOME.tolist()], 0, 0.0, None, {})]
    for k in kinds[:2]:
        st.append((k, door[k]["q"], door[k]["door"], door[k]["grip"], None, {**dsk, ("fingers", "door handle"): None} if k == "pull handle" else dsk))
    def add_pick(n):
        b = res[n][0]; pr = PICKS[n][0]; phi = 100 if pr == "H2S" else 0; w, d, h, gh, tilt = b["part"]
        ps = {("fingers", pr + " bed"): 2.0, ("held part", pr + " bed"): None}
        st.append((n + ": reach in", [q.tolist() for q in b["into"]], phi, b["grip"], None, ps))
        st.append((n + ": lift and pull out", [q.tolist() for q in b["lift"] + b["out"][1:]], phi, float(w), (w, d, h, gh, tilt, KG[n]), ps))
        W = M.world(phi); best = None
        for z in (gh + 25, gh + 60, gh + 120):
            for yaw in range(0, 180, 15):
                for tl in {tilt, 30, 60}:
                    for q in M.ik([*BIN, z], M.hand(yaw, tl)):
                        if free(q, W, float(w), (w, d, h, gh, tilt), {}):
                            c = np.abs(q - b["out"][-1]).max() + abs(tl - tilt)
                            if best is None or c < best[0]:
                                best = (c, q)
        if best is None:
            sys.exit(n + ": no pose over the bin")
        st.append((n + ": drop in bin", [best[1].tolist()], phi, float(w), (w, d, h, gh, tilt, KG[n]), {}))
    st.append(("fold back", [HOME.tolist()], 100, 0.0, None, {}))
    add_pick("H2S big part")
    for k in kinds[2:]:
        st.append((k, door[k]["q"], door[k]["door"], door[k]["grip"], None, dsk))
    st.append(("fold back again", [HOME.tolist()], 0, 0.0, None, {}))
    add_pick("Ender part")
    st.append(("back home", [HOME.tolist()], 0, 0.0, None, {}))
    jobs = []
    for i, (a, b) in enumerate(zip(st, st[1:])):
        phi = a[2][-1] if isinstance(a[2], range) or isinstance(a[2], list) else a[2]
        part = b[4][:5] if a[4] and b[4] else None
        g = b[3]
        jobs.append((f"to {b[0]}", a[1][-1], b[1][0], phi, g, part, {**a[5], **b[5]}))
    moves = {n: (p, why) for n, p, why in pool.imap_unordered(rrt, jobs)}
    bad = [(n, w) for n, (p, w) in moves.items() if not p]
    print("moves", len(moves), "failed", bad, "s", round(time.time() - t0))
    if bad:
        sys.exit(1)
    segs = []
    for i, s in enumerate(st):
        if i:
            j = jobs[i - 1]; p = moves[j[0]][0]
            segs.append((j[0], p, [j[3]] * len(p), j[4], s[4] if j[5] else None, j[6]))
        d = list(s[2]) if not isinstance(s[2], (int, float)) else [s[2]] * len(s[1])
        segs.append((s[0], s[1], d, s[3], s[4], s[5]))
    rc = pool.map(recheck, segs, chunksize=1)
    hits = [h for r in rc for h in r[2]]; n = sum(r[3] for r in rc); L = np.max([r[4] for r in rc], 0); gap = min(r[1] for r in rc)
    q0 = [0, 0, 0, 0, 0, 0]
    ext = M.load(q0, 1.5)
    pull = np.zeros(6)
    for nm in PICKS:                                              # 40 N sideways pull while unsticking the print
        for q in res[nm][0]["lift"]:
            for F in ([0, -40.0, 0], [40.0, 0, 0], [0, 0, -40.0]):
                pull = np.maximum(pull, M.load(q, 0, F))
    dr = np.zeros(6)
    for k in kinds:                                               # 40 N on the door, square to it
        for q, phi in zip(door[k]["q"], door[k]["door"]):
            a = math.radians(phi); f = np.array([math.sin(a), math.cos(a), 0]) * (40 if "shut" not in k else -40)
            dr = np.maximum(dr, M.load(q, 0, f))
    print("hits", len(hits), hits[:4], "of", n, "poses, smallest gap", round(gap, 1))
    rows = [("Carrying 1.5 kg, whole cycle", L, M.RATED), ("Fully stretched, 1.5 kg", ext, M.RATED), ("Unsticking a print, 40 N", pull, M.PEAK), ("Door, 40 N", dr, M.PEAK)]
    for nm, v, lim in rows:
        print(f"{nm:32s}", v.round(1).tolist(), (100 * v / lim).round().astype(int).tolist(), "%")
    json.dump(dict(A=M.A, home=HOME.tolist(), bin=BIN, segs=[dict(name=s[0], q=s[1], door=s[2], grip=s[3], part=s[4]) for s in segs],
                   picks={k: dict(printer=v[0], x=v[1], y=v[2], size=v[3], z=M.ZP if v[0] == "H2S" else M.E["z"], kg=KG[k]) for k, v in PICKS.items()},
                   hits=len(hits), poses=n, gap=gap, loads=[dict(name=nm, Nm=v.round(1).tolist(), limit=lim.tolist()) for nm, v, lim in rows]),
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arm6_cycle.json"), "w"))
    print("total s", round(time.time() - t0))

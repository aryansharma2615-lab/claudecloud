"""Sag of the two aluminium tubes with the arm stretched flat (hand calculation, numerically integrated). Printed joints and motor play NOT included."""
import json
import os

import numpy as np
import arm6 as M

PAY, E = 1.5, 69000.0                                   # kg, N/mm2 aluminium
I1, I2 = (50**4 - 44**4) / 12, (40**4 - 36**4) / 12     # upper 50x50x3, forearm 40x40x2
l1, l2, t = M.A["l1"], M.A["l2"], M.A["tool"]
loads = [({"upper": 0, "fore": l1, "tool": l1 + l2}[n] + k * {"upper": l1, "fore": l2, "tool": 1}[n], m) for n, k, m in M.MASS] + [(l1 + l2 + t, PAY)]


def sag(ls):
    x = np.linspace(0, l1 + l2 + t, 4000); dx = x[1]
    Mb = sum(m * 9.81 * np.clip(p - x, 0, None) for p, m in ls)
    I = np.where(x < l1, I1, np.where(x < l1 + l2, I2, 1e12))
    return float(np.sum(np.cumsum(Mb / (E * I)) * dx) * dx)


full, own = sag(loads), sag(loads[:-1])
json.dump(dict(total_mm=round(full, 2), own_weight_mm=round(own, 2), from_print_mm=round(full - own, 2)), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arm6_sag.json"), "w"))
print(f"tube sag {full:.2f} mm, own weight {own:.2f}, extra from a 1.5 kg print {full - own:.2f}; moving mass {sum(m for _, _, m in M.MASS):.1f} kg; 0.1 deg of shoulder play = {965 * 0.001745:.1f} mm at the fingertips")

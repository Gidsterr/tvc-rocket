"""Vertical 1-D flight for each Estes motor option. Run with any Python 3. motors.json = ThrustCurve samples."""
import json, math
from pathlib import Path
M = {"5f4294d200023100000003f8": ("E16-0", .084, .040), "5f4294d200023100000003f2": ("F15-0", .102, .060),
     "5f4294d20002310000000020": ("D12-0", .044, .0211)}
A, CD, ROD = math.pi * .03302**2, 0.65, 1.5      # Cd assumed; 1.5 m of guided rod
def fly(samples, m0, prop):
    t = [0.0] + [s["time"] for s in samples]; f = [0.0] + [s["thrust"] for s in samples]
    itot = sum((f[i] + f[i+1]) / 2 * (t[i+1] - t[i]) for i in range(len(t) - 1))
    T = h = v = used = 0.0; dt = .001; rod = vmax = 0
    while v >= 0 and T < 60:
        th = next((f[i] + (f[i+1]-f[i]) * (T-t[i]) / (t[i+1]-t[i]) for i in range(len(t)-1) if t[i] <= T < t[i+1]), 0)
        used += th * dt; m = m0 - prop * used / itot
        a = th / m - 9.81 - .5 * 1.2 * v * abs(v) * CD * A / m
        if h <= 0 and a < 0: a = 0
        v += a * dt; h += v * dt; T += dt; vmax = max(vmax, v)
        if not rod and h >= ROD: rod = v
        if h <= 0 and T > t[-1]: break
    return itot, h, vmax, rod, T
seen = set()
for r in json.loads((Path(__file__).parent / "motors.json").read_text())["results"]:
    n, mm, prop = M[r["motorId"]]
    if n in seen: continue
    seen.add(n)
    for dry in (.57,):   # tvc_v2.py mass_report() minus the motor
        i, h, vm, rod, T = fly(r["samples"], dry + mm, prop)
        print(f"{n} dry {dry*1000:.0f} g liftoff {(dry+mm)*1000:.0f} g: impulse {i:.1f} Ns, T/W avg {i/r['samples'][-1]['time']/(dry+mm)/9.81:.1f}, "
              f"apogee {h:.0f} m ({h*3.281:.0f} ft), vmax {vm:.0f} m/s, off {ROD} m rod {rod:.1f} m/s, t_apogee {T:.1f} s")

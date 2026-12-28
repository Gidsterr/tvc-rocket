"""Gimbal by itself for the SG90 bench test: one STEP with an assembled copy and a pulled-apart copy, every piece its own component.
Run: sh run.sh gimbal_only.py"""
from tvc_v2 import *


def sg90(axis):
    """Same mounting face as the MG90S. 22.7 x 12.2 x 27 case, ear underside 17 up, shaft 5.9 from the end: measure yours."""
    fwd = PITCH_ST - 17.1 if axis == "pitch" else YAW_ST - 5.7
    sh = fwd + 22.7 - 5.9 if axis == "pitch" else fwd + 5.9
    b, y0, y1 = 2.25 - 17, SERVO_R - 6.1, SERVO_R + 6.1
    s = box(b, b + 27, y0, y1, fwd, fwd + 22.7) + box(2.25, 4.75, y0, y1, fwd - 4.8, fwd + 27.5)
    s += Pos(b + 28.65, SERVO_R, st(sh)) * Rot(0, 90, 0) * Cylinder(2.4, 3.3)
    return Rot(0, 0, -90) * s if axis == "yaw" else s


def sleeve(az, r0):
    return radial(5.8, az, PIVOT_ST, r0, r0 + 2.5) - radial(3.3, az, PIVOT_ST, r0 - 1, r0 + 4)


g = {**static, **pose(0, 0)}
RING_Z, MOUNT_Z, RET_Z = -80, -165, -185
# label: (solid, how far it moves in the pulled-apart copy, colour)
P = {"PRINT 1 - gimbal frame": (g["gimbal_frame"], (0, 0, 0), 0xE0B020),
     "PRINT 2 - inner ring": (g["inner_ring"], (0, 0, RING_Z), 0xC23B3B),
     "PRINT 3 - motor mount": (g["motor_mount"], (0, 0, MOUNT_Z), 0x4A6FA5),
     "PRINT 4 - motor retainer": (g["retainer"], (0, 0, RET_Z), 0x6FB07F),
     "BUY - pitch servo SG90": (sg90("pitch"), (50, 0, 0), 0x3C6EA5), "BUY - yaw servo SG90": (sg90("yaw"), (0, -50, 0), 0x3C6EA5),
     "BUY - pitch servo horn": (g["pitch_horn"], (68, 0, 0), 0xF2F2F2), "BUY - yaw servo horn": (g["yaw_horn"], (0, -68, 0), 0xF2F2F2),
     "MAKE - pitch pushrod": (g["pitch_rod"], (30, 45, 0), 0xB8BCC2), "MAKE - yaw pushrod": (g["yaw_rod"], (45, -45, 0), 0xB8BCC2)}
for ax, az, rs, rb, z in (("outer", 0, 23.5, 26.1, 0), ("outer", 180, 23.5, 26.1, 0), ("inner", 90, 18.2, 20.8, RING_Z), ("inner", 270, 18.2, 20.8, RING_Z)):
    c, s = round(math.cos(math.radians(az))), round(math.sin(math.radians(az)))
    n = f"{ax} pivot {1 if az < 180 else 2}"
    sc = g[{0: "screw_x1", 180: "screw_x2", 90: "screw_y1", 270: "screw_y2"}[az]]
    for lab, part, d, col in ((f"PRINT 5 - spacer, {n}", spacer(az, rs), 16, 0x8E5BB5), (f"PRINT 6 - sleeve, {n}", sleeve(az, rb), 24, 0x2FA7A0),
                              (f"SCREW - M3x{10 if ax == 'outer' else 8}, {n}", sc, 40, 0x909090)):
        P[lab] = (part, (c * d, s * d, z), col)

for servo in ("pitch", "yaw"):
    a = P[f"BUY - {servo} servo SG90"][0]
    for n, (b, _, _) in P.items():
        if servo not in n:
            assert overlap(a, b) < 0.05, f"{servo} SG90 hits {n}: {overlap(a, b):.2f}"
print("SG90s fit, no overlaps")


def copy(name, exploded, shift):
    kids = []
    for n, (s, d, col) in P.items():
        k = Pos(*(shift + Vector(*d) if exploded else shift)) * Pos(0, 0, PIVOT_ST) * s
        k.label, k.color = n, Color(col)
        kids.append(k)
    return Compound(label=name, children=kids)


out = OUT / "TVC gimbal only.step"
export_step(Compound(label="TVC gimbal", children=[copy("Assembled", False, Vector(0, 0, 0)), copy("Pulled apart", True, Vector(220, 0, 0))]), str(out))
print("wrote", out, len(P), "parts per copy")

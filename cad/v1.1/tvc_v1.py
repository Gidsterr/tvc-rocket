"""TVC rocket v1 airframe + gimbal, code-CAD (build123d). Dimensions from vault note "11 CAD Spec".

Frame: z = -station (nose tip at z=0, aft is negative). +X = pitch-pin axis, +Y = yaw-pin axis.
Run:  .venv/Scripts/python tvc_v1.py [--layout v1.0|v1.1] [--no-export]
Writes exports/ (STEP assembly + one STL per printed part) and prints the clearance report.
"""
import math, sys, itertools
from pathlib import Path
from build123d import *

LAYOUT = sys.argv[sys.argv.index("--layout") + 1] if "--layout" in sys.argv else "v1.1"
OUT = Path(__file__).parent / "exports"

# ---- parameters (note 11) ----
TUBE_OD, TUBE_ID = 66.04, 64.97
FIT_SLIDE, FIT_GLUE = 0.35, 0.25
GLUE_OD = TUBE_ID - FIT_GLUE            # 64.72, every glued-in part
NOSE_L, SHOULDER_L = 200, 50
PIVOT_ST = 621
GIMBAL_HARD = 7.0
ARM_R, ARM_ST = 27, 607
# v1.0 = note 11 as written; v1.1 = fixes found by this script (see vault note 15)
MOUNT_AFT = 685 if LAYOUT == "v1.0" else 695   # F15 is 114 long: 581 -> 695, retainer must sit past it
IR_ID = 38.0 if LAYOUT == "v1.0" else 39.0       # note-11 rule: gap < 0.5 mm -> grow ir_id 1 mm (0.48 at 7/7)
POST_R0 = 20.5 if LAYOUT == "v1.0" else 19.5   # pitch-arm post moved inward: 0.28 -> >0.5 mm at -7 deg


def st(s):
    return -s


def tube(ro, ri, a, b):
    """Hollow cylinder between stations a (fwd) and b (aft)."""
    c = Cylinder(ro, b - a, align=(Align.CENTER, Align.CENTER, Align.MIN))
    if ri > 0:
        c -= Cylinder(ri, b - a, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(0, 0, st(b)) * c


def box(x0, x1, y0, y1, s0, s1):
    """Axis-aligned box from x/y ranges and a station range (s0 fwd < s1 aft)."""
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, st((s0 + s1) / 2)) * Box(x1 - x0, y1 - y0, s1 - s0)


def radial_hole(d, az_deg, s, r0, r1):
    """Hole of diameter d along a radius at azimuth az (0 = +X, 90 = +Y), from r0 to r1."""
    h = Pos(0, 0, (r0 + r1) / 2) * Cylinder(d / 2, r1 - r0)       # along Z
    return Pos(0, 0, st(s)) * Rot(0, 0, az_deg) * Rot(0, 90, 0) * h  # Z -> X, then spin


def revolve_profile(pts):
    """pts = [(r, station), ...] closed loop in the r-z half plane, revolved about the axis."""
    return revolve(make_face(Polyline(*[(r, 0, st(s)) for r, s in pts], close=True)), Axis.Z)


# ---- nose cone: tangent ogive, hollow, shoulder, bulkhead, latch notch ----
def nose_cone():
    R, L, wall = TUBE_OD / 2, NOSE_L, 1.2
    rho = (R * R + L * L) / (2 * R)
    y = lambda x: math.sqrt(rho**2 - (L - x) ** 2) + R - rho
    n = 60
    outer = [(y(L * i / n), L * i / n) for i in range(n + 1)]          # tip -> base
    sh_o, sh_i = (TUBE_ID - FIT_SLIDE) / 2, (TUBE_ID - FIT_SLIDE) / 2 - 1.6
    inner = [(y(x) - wall, x) for x in [15 + (L - 15) * i / n for i in range(n, -1, -1)]]
    pts = [(0, 0)] + outer[1:] + [(sh_o, L), (sh_o, L + SHOULDER_L), (0, L + SHOULDER_L),
                                  (0, L + SHOULDER_L - 2), (sh_i, L + SHOULDER_L - 2), (sh_i, L)] \
        + inner + [(0, 15)]
    part = revolve_profile(pts)
    part -= box(-3, 3, sh_o - 3, sh_o + 1, 238, 242)                  # latch notch at +Y
    return part


def body_tube():
    t = tube(TUBE_OD / 2, TUBE_ID / 2, 200, 700)
    for az in (0, 180):
        t -= radial_hole(3.5, az, PIVOT_ST, 31, 34)                    # pivot screws (outer ring)
    for az in (45, 135, 225, 315):
        t -= radial_hole(3.2, az, PIVOT_ST, 31, 34)                    # ring retention screws
    for az in (0, 120, 240):
        t -= radial_hole(2.0, az + 60, 440, 31, 34)                    # baro vents
    slot = box(-4, 4, 31, 34, 420, 448)                                # 28 x 8 access slot
    t -= Rot(0, 0, 17 - 90) * slot                                     # 17 deg from plate edge (+X) toward board (+Y)
    return t


def latch_ring():
    r = tube(GLUE_OD / 2, 27, 250, 270)
    return r - box(-6.3, 6.3, 22, 33, 251, 269)                        # SG90 pocket at +Y


def sg90():
    return box(-6.1, 6.1, 22.2, 31.5, 251.5, 268.5)                       # stand-in body in its pocket, tabs omitted


def sled():
    s = tube(GLUE_OD / 2, 0, 385, 390) - Pos(0, 20, st(387.5)) * Cylinder(1, 5)   # kevlar loop hole
    s += tube(GLUE_OD / 2, 0, 505, 510) - Pos(0, -8, st(507.5)) * Cylinder(3, 5)  # wire pass
    s += box(-28, 28, -1.5, 1.5, 390, 505)                             # center plate
    for sst in (404.7, 475.3):
        for x in (21.3, -9.3):
            s += Pos(x, 4.0, st(sst)) * Rot(90, 0, 0) * Cylinder(3, 5)  # standoffs on +Y face
    return s


def pcb():
    return box(-13, 25, 6.5, 8.1, 401, 479)


def battery():
    return box(-9, 9, -16.5, -1.5, 440, 503)


def servo_frame():
    f = tube(GLUE_OD / 2, 29.36, 510, 614)
    for az in (0, 90):
        f -= Rot(0, 0, az) * box(28, 34, -6, 6, 594, 614)              # arm clearance slots
    for az in (60, 180, 300):
        f -= Rot(0, 0, az) * Pos(30.9, 0, st(614) + 4) * Cylinder(1.6, 8)
    return f


def outer_ring():
    r = tube(GLUE_OD / 2, 25.0, 614, 628)
    for az in (0, 180):
        r -= radial_hole(6.0, az, PIVOT_ST, 24, 27.5)                  # MR63ZZ seat from inside
        r -= radial_hole(3.2, az, PIVOT_ST, 24, 33)
    for az in (45, 135, 225, 315):
        r -= radial_hole(4.0, az, PIVOT_ST, 27, 33)                    # heat-set inserts
    for az in (60, 180, 300):
        r -= Rot(0, 0, az) * Pos(30.9, 0, st(614) - 2.5) * Cylinder(2.0, 5)
    return r


def inner_ring():
    r = tube(23.5, IR_ID / 2, 615, 627)
    # pitch arm at +Y: post up from the forward face, then radial bar carrying the ball stud
    r += box(-3, 3, POST_R0, POST_R0 + 3, 605, 615.5)
    r += box(-3, 3, POST_R0, 29.5, 605, 609)
    r -= Pos(0, ARM_R, st(ARM_ST)) * Rot(0, 90, 0) * Cylinder(0.9, 7)  # M2 pilot, tangential
    for az in (0, 180):
        r -= radial_hole(2.5, az, PIVOT_ST, 18, 24)                    # pin thread (outer pivots)
    for az in (90, 270):
        r -= radial_hole(6.0, az, PIVOT_ST, 18.5, 21.5)                # MR63ZZ seat from inside
        r -= radial_hole(3.2, az, PIVOT_ST, 18, 24)
    return r


def motor_mount():
    m = tube(17.65, 14.65, 581, MOUNT_AFT) + tube(17.65, 10.0, 579, 581)  # body + thrust lip
    for az in (90, 270):
        m += Pos(0, 0, st(PIVOT_ST)) * Rot(0, 0, az) * Rot(0, 90, 0) * Pos(0, 0, 16.9) * Cylinder(3.0, 2.6)  # boss to r 18.2
        m -= radial_hole(2.5, az, PIVOT_ST, 15.2, 18.6)                # M3 pilot 3 deep, 0.55 short of bore
    m += box(15, 29.5, -3, 3, 605, 609)                                  # yaw arm at +X (bar merges into the wall; add a fillet in the slicer/Fusion)
    m -= Pos(ARM_R, 0, st(ARM_ST)) * Rot(90, 0, 0) * Cylinder(0.9, 7)
    m -= tube(14.65, 0, 581, MOUNT_AFT)                                      # keep the motor bore clean
    return m


def retainer():
    return tube(17.65, 12.0, MOUNT_AFT, MOUNT_AFT + 3)


def motor():
    return tube(14.5, 0, 581, 695)


def mg90s(shaft_st, axis, layout):
    """MG90S with shaft tangential. Returns (body, horn_ball_xyz).
    v1.0 = note 11 literally: horn plane on the arm azimuth, body hangs 32.5 mm along one chord.
    v1.1 = body centred on the chord, horn plane offset 16.25 mm, pushrod angled into the arm."""
    B, C, A, D = 22.8, 28.4, 32.5, 12.4
    if layout == "v1.0":
        rs, t0 = 18.0, -A                    # shaft radius, case bottom along tangential axis
    else:
        rs, t0 = 12.6, -A / 2
    fwd = shaft_st - (B - 5.7) if axis == "pitch" else shaft_st - 5.7
    case = box(t0, t0 + C, rs - D / 2, rs + D / 2, fwd, fwd + B)
    tabs = box(t0 + 18.5, t0 + 21.0, rs - D / 2, rs + D / 2, fwd - 4.65, fwd + B + 4.65)
    spline = Pos(t0 + C + 2.05, rs, st(shaft_st)) * Rot(0, 90, 0) * Cylinder(2.4, 4.1)
    horn = box(t0 + A, t0 + A + 1.5, rs - 2.5, rs + 9 + 1, shaft_st - 2.5, shaft_st + 2.5)
    s = case + tabs + spline + horn
    ball = (t0 + A + 0.75, rs + 9, st(shaft_st))
    if axis == "yaw":                        # rotate pitch layout (+Y side) to the +X side, horn toward -Y
        rot = Rot(0, 0, -90)
        s = rot * s
        ball = (ball[1], -ball[0], ball[2])
    return s, ball


def pushrod(p0, p1, d=2.0):
    v = Vector(p1) - Vector(p0)
    return Pos(*p0) * Location(Plane(origin=(0, 0, 0), z_dir=v)) * \
        Cylinder(d / 2, v.length, align=(Align.CENTER, Align.CENTER, Align.MIN))


def fin_can():
    c = tube(34.8, 33.2, 620, 700)
    for az in (30, 150, 270):
        prof = [(34.0, 620), (89.8, 650), (89.8, 690), (34.0, 700)]   # root 80, tip 40, span 55, sweep 30
        f = extrude(make_face(Polyline(*[(r, -1.5, st(s)) for r, s in prof], close=True)), amount=3, dir=(0, 1, 0))
        c += Rot(0, 0, az) * f
    return c - tube(33.2, 0, 620, 700)


# ---- build ----
layout = LAYOUT
pitch_servo, pitch_horn = mg90s(556 if layout == "v1.0" else 558, "pitch", layout)
yaw_servo, yaw_horn = mg90s(526 if layout == "v1.0" else 522, "yaw", layout)
pitch_arm_ball = (0 if layout == "v1.0" else 4, ARM_R, st(ARM_ST))
yaw_arm_ball = (ARM_R, 0 if layout == "v1.0" else -4, st(ARM_ST))

static = {
    "nose": nose_cone(), "tube": body_tube(), "latch_ring": latch_ring(), "sg90": sg90(),
    "sled": sled(), "pcb": pcb(), "battery": battery(), "servo_frame": servo_frame(),
    "outer_ring": outer_ring(), "pitch_servo": pitch_servo, "yaw_servo": yaw_servo, "fin_can": fin_can(),
}
inner = {"inner_ring": inner_ring()}
mount = {"motor_mount": motor_mount(), "retainer": retainer(), "motor": motor()}


def gimbal_pose(pitch, yaw):
    """Pitch = rotation about X (inner ring + mount); yaw = rotation about Y (mount only)."""
    zp = st(PIVOT_ST)
    li = Pos(0, 0, zp) * Rot(pitch, 0, 0) * Pos(0, 0, -zp)
    lm = Pos(0, 0, zp) * Rot(pitch, 0, 0) * Rot(0, yaw, 0) * Pos(0, 0, -zp)
    return {**{k: li * v for k, v in inner.items()}, **{k: lm * v for k, v in mount.items()}}


def gap(a, b):
    if (a & b).volume > 1e-3:
        return -round((a & b).volume, 2)     # negative = overlap volume, mm^3
    return round(a.distance_to(b), 2)


def report():
    print(f"== layout {layout} ==")
    # 1) static assembly: no overlaps anywhere
    every = {**static, **gimbal_pose(0, 0)}
    bad = []
    for (na, a), (nb, b) in itertools.combinations(every.items(), 2):
        v = (a & b).volume
        if v > 1e-3:
            bad.append((na, nb, round(v, 2)))
    print("static overlaps (mm^3):", bad or "none")
    # 2) gimbal sweep: moving parts vs everything at 0 and the four 7-degree corners
    pairs = [("motor_mount", "inner_ring"), ("inner_ring", "outer_ring"), ("motor_mount", "outer_ring"),
             ("motor_mount", "servo_frame"), ("inner_ring", "servo_frame"), ("motor_mount", "pitch_servo"),
             ("motor_mount", "yaw_servo"), ("inner_ring", "pitch_servo"), ("motor", "tube"), ("motor_mount", "tube")]
    poses = [(0, 0)] + [(p * GIMBAL_HARD, y * GIMBAL_HARD) for p in (-1, 1) for y in (-1, 1)] + \
            [(GIMBAL_HARD, 0), (-GIMBAL_HARD, 0), (0, GIMBAL_HARD), (0, -GIMBAL_HARD)]
    print("min gap mm (negative = overlap mm^3) per pose (pitch,yaw):")
    print(f"{'pair':32s}" + "".join(f"{str(p):>12s}" for p in poses))
    worst = {}
    for na, nb in pairs:
        row = []
        for p in poses:
            g = {**static, **gimbal_pose(*p)}
            row.append(gap(g[na], g[nb]))
        worst[(na, nb)] = min(row)
        print(f"{na + ' / ' + nb:32s}" + "".join(f"{v:12.2f}" for v in row))
    # 3) servos must sit inside the frame bore
    for n in ("pitch_servo", "yaw_servo"):
        print(f"{n} vs servo_frame: {gap(static[n], static['servo_frame'])}   vs tube: {gap(static[n], static['tube'])}")
    # 4) pushrod geometry
    for n, h, a in (("pitch", pitch_horn, pitch_arm_ball), ("yaw", yaw_horn, yaw_arm_ball)):
        v = Vector(a) - Vector(h)
        ang = math.degrees(math.acos(abs(v.Z) / v.length))
        print(f"{n} rod: length {v.length:.1f} mm, angle off axis {ang:.1f} deg, horn ball r = {math.hypot(h[0], h[1]):.1f}")
    return worst


# ---- recovery bay: does the parachute fit and get out? ----
BAY_FWD, BAY_AFT = 270, 385          # latch ring aft face -> forward avionics bulkhead
NYLON = 1.14                         # g/cm3
PACK_FRAC = 0.30                     # shortcut: hand-packed density guess; measure a real packed chute and replace
SPRING_STACK = 25                    # shortcut: pusher plate 3 + compressed spring 22 mm, guess until the spring is bought
CORD_CM3 = (1000 * 5 + 1500 * 9.5) / 1000 / PACK_FRAC   # 1 m Kevlar ~5 mm2 + 1.5 m flat elastic ~9.5 mm2, packed
CHUTE_G = {24: 28 * (24 / 30) ** 2, 30: 28.0, 36: 28 * (36 / 30) ** 2}   # 30" = Top Flight PAR-30TM listing, others scaled by area


def clear_bore():
    """Radius of the largest centred cylinder that passes the latch ring + latch servo (what the chute must squeeze through)."""
    axis = tube(0.01, 0, BAY_FWD - 25, BAY_FWD)
    return min(axis.distance_to(static["latch_ring"]), axis.distance_to(static["sg90"]))


def recovery_check(chute_in=30):
    r_clear = clear_bore()
    pack_r = r_clear - 1.0                                   # 1 mm radial slack so it can't jam
    area_pack, area_bay = math.pi * (pack_r / 10) ** 2, math.pi * (TUBE_ID / 20) ** 2
    cord_len = CORD_CM3 / area_bay * 10                      # cord Z-folded across the full bore, under the chute
    print(f"\nrecovery bay {BAY_FWD}-{BAY_AFT} = {BAY_AFT - BAY_FWD} mm; clear bore through latch ring "
          f"r = {r_clear:.1f} mm -> chute pack diameter {2 * pack_r:.1f} mm")
    print(f"stack: spring {SPRING_STACK} + cord {cord_len:.0f} mm (packing fraction {PACK_FRAC})")
    for d, g in CHUTE_G.items():
        vol = g / NYLON / PACK_FRAC
        L = vol / area_pack * 10
        spare = (BAY_AFT - BAY_FWD) - SPRING_STACK - cord_len - L
        print(f"  {d} in chute ~{g:4.1f} g, packed {vol:5.0f} cm3 = {2 * pack_r:.0f} x {L:3.0f} mm -> spare {spare:+5.0f} mm")
    # stand-in solids for the chosen chute, stacked aft -> fwd: spring, cord, chute
    L = CHUTE_G[chute_in] / NYLON / PACK_FRAC / area_pack * 10
    s0 = BAY_AFT - SPRING_STACK
    parts = {"spring_stack": tube(TUBE_ID / 2 - 1, 0, s0, BAY_AFT),
             "shock_cord": tube(TUBE_ID / 2 - 1, 0, s0 - cord_len, s0),
             f"chute_{chute_in}in": tube(pack_r, 0, s0 - cord_len - L, s0 - cord_len)}
    for n, a in parts.items():
        for m in ("tube", "latch_ring", "sg90", "sled", "nose"):
            v = (a & static[m]).volume
            if v > 1e-3:
                print(f"  OVERLAP {n} / {m}: {v:.1f} mm3")
    return parts


if __name__ == "__main__":
    report()
    recovery = recovery_check(30)
    if "--no-export" not in sys.argv:
        OUT.mkdir(exist_ok=True)
        rods = {"pitch_rod": pushrod(pitch_horn, pitch_arm_ball), "yaw_rod": pushrod(yaw_horn, yaw_arm_ball)}
        allp = {**static, **gimbal_pose(0, 0), **rods, **recovery}
        colors = {"nose": "orange", "tube": "tan", "fin_can": "orange", "motor": "gray20", "pcb": "darkgreen",
                  "battery": "royalblue", "pitch_servo": "steelblue", "yaw_servo": "steelblue", "sg90": "steelblue"}
        kids = []
        for name, s in allp.items():
            s.label = name
            s.color = Color(colors.get(name, "lightgray"))
            kids.append(s)
        asm = Compound(label=f"tvc_{layout}", children=kids)
        export_step(asm, str(OUT / f"tvc_{layout}_assembly.step"))
        printed = {"nose": "pla", "latch_ring": "petg", "sled": "pla", "servo_frame": "petg",
                   "outer_ring": "petg", "inner_ring": "petg", "motor_mount": "pacf", "retainer": "pacf", "fin_can": "pla"}
        dens = {"pla": 1.24, "petg": 1.27, "pacf": 1.2}
        print("\nprinted part solid volume / mass at 100% infill (upper bound):")
        for n, mat in printed.items():
            export_stl(allp[n], str(OUT / f"tvc_{layout}_{n}_{mat}.stl"))
            v = allp[n].volume
            print(f"  {n:12s} {v / 1000:7.1f} cm3  {v / 1000 * dens[mat]:6.1f} g")
        (OUT / "render").mkdir(exist_ok=True)
        for n, s in allp.items():   # one STL per part, assembled positions, for rendering
            export_stl(s, str(OUT / "render" / f"{n}.stl"))
        print("exported to", OUT)

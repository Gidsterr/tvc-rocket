"""TVC rocket v2 airframe + gimbal (build123d), sized for an Estes E16-0 (29 x 114 mm) and the 78 x 38 mm flight computer.

Frame: z = -station (theoretical nose tip at z=0, aft is negative). +X = pitch-pin axis, +Y = yaw-pin axis.
Run:  sh run.sh tvc_v2.py [--no-export]     Checks fit + gimbal sweep (asserts), then writes exports_v2/.
Changes from v1.1 and why: vault note 16.
"""
import math, sys, itertools
from pathlib import Path
from build123d import *

HERE = Path(__file__).parent
OUT = HERE / "exports_v2"
PCB_STEP = HERE.parent / "kicad/tvc_fc/out/tvc_fc.step"

# ---- parameters ----
TUBE_OD, TUBE_ID = 66.04, 64.97            # Estes BT-80
R_GLUE = (TUBE_ID - 0.25) / 2              # glued parts
R_SLIDE = (TUBE_ID - 0.35) / 2             # nose shoulder and the slide-out avionics/gimbal module
NOSE_L, SHOULDER_L, TIP_R = 200, 50, 5.0
TUBE_AFT = 700
MOTOR_D, MOTOR_L, MOTOR_FWD = 29.0, 114, 581   # E16-0 (same case as F15-0)
MOUNT_AFT = MOTOR_FWD + MOTOR_L
PIVOT_ST = 621
SOFT, HARD = 5.0, 7.0                      # deg, firmware limit / mechanical check
ARM_R, ARM_TIP, ARM_ST, HORN_R = 26.5, 28.8, 607, 9   # tip turns inside the 29.36 mm bore during assembly
PITCH_ST, YAW_ST = 561, 522                # servo shaft stations
SERVO_R = 12.6                             # servo shaft distance from the rocket axis
MIN_GAP = 0.5
FIN_ROOT, FIN_TIP, FIN_SPAN, FIN_SWEEP, FIN_T = 80, 45, 85, 35, 2.4   # sized by mass_report() for >= 1 caliber
AXES4, DIAG4 = (0, 90, 180, 270), (45, 135, 225, 315)


def st(s):
    return -s


def tube(ro, ri, a, b):
    """Hollow cylinder between stations a (fwd) and b (aft)."""
    c = Cylinder(ro, b - a, align=(Align.CENTER, Align.CENTER, Align.MIN))
    if ri > 0:
        c -= Cylinder(ri, b - a, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(0, 0, st(b)) * c


def box(x0, x1, y0, y1, s0, s1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, st((s0 + s1) / 2)) * Box(x1 - x0, y1 - y0, s1 - s0)


def rod(x, y, r, a, b):
    """Cylinder parallel to the rocket axis."""
    return Pos(x, y, 0) * tube(r, 0, a, b)


def radial(d, az, s, r0, r1):
    """Cylinder of diameter d along a radius at azimuth az (0 = +X, 90 = +Y)."""
    return Pos(0, 0, st(s)) * Rot(0, 0, az) * Rot(0, 90, 0) * Pos(0, 0, (r0 + r1) / 2) * Cylinder(d / 2, r1 - r0)


def wedge(az0, az1, r, s0, s1):
    """Pie slice (az1 - az0 < 90) used to cut windows."""
    p = [(0, 0)] + [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in (az0, (az0 + az1) / 2, az1)]
    return Pos(0, 0, st(s1)) * extrude(make_face(Polyline(*p, close=True)), amount=s1 - s0)


# ---- nose: ogive with a rounded tip; open base so it prints tip-up with no supports ----
def ogive(L=NOSE_L, R=TUBE_OD / 2):
    rho = (R * R + L * L) / (2 * R)
    return rho, (lambda x: math.sqrt(rho**2 - (L - x) ** 2) + R - rho)


def nose_tip():
    """Rounded tip tangent to the ogive: (apex station, tangent station, sphere centre station)."""
    rho, _ = ogive()
    R = TUBE_OD / 2
    c = NOSE_L - math.sqrt((rho - TIP_R) ** 2 - (rho - R) ** 2)
    yt = TIP_R * (rho - R) / (rho - TIP_R)
    return c - TIP_R, c - math.sqrt(TIP_R**2 - yt**2), c


def nose():
    _, y = ogive()
    apex, xt, c = nose_tip()
    L, wall, ri = NOSE_L, 1.2, R_SLIDE - 1.6
    v = lambda r, s: (r, 0, st(s))
    ang = math.acos((c - xt) / TIP_R) / 2                         # half-way along the rounded tip
    edges = [ThreePointArc(v(0, apex), v(TIP_R * math.sin(ang), c - TIP_R * math.cos(ang)), v(y(xt), xt)),
             ThreePointArc(v(y(xt), xt), v(y(110), 110), v(y(L), L)),
             Polyline(v(y(L), L), v(R_SLIDE, L), v(R_SLIDE, L + SHOULDER_L), v(ri, L + SHOULDER_L), v(ri, L), v(y(L) - wall, L)),
             ThreePointArc(v(y(L) - wall, L), v(y(110) - wall, 110), v(y(24) - wall, 24)),
             Polyline(v(y(24) - wall, 24), v(0, 24), v(0, apex))]
    return revolve(make_face(edges), Axis.Z)


# latch servo: shaft points forward at (LX, LY); horn swings from +Y (open) to +X (locked) into the hook notch
LX, LY, LCASE = 11.35 - 5.9, 21.7, 258     # 5.9 = shaft offset from the case end, estimate: measure the servo


def nose_base():
    """Glued into the shoulder after the cord is tied. Carries the latch hook and the shock-cord bar."""
    b = tube(R_SLIDE - 1.6 - 0.15, 0, 245, 250)
    b += box(11.6, 15.4, 15.6, 25.0, 249, 260)
    b -= box(11, 16, 18.9, 26, 253.8, 257)                       # notch, open toward +Y
    for x in (-5, 5):
        b -= rod(x, -14, 2, 244, 251)                            # tie the cord around the 6 mm bar between the holes
    return b


def latch_ring():
    r = tube(R_GLUE, 27, 250, 274)
    for x0, x1 in ((-16.4, -11.6), (11.6, 16.4)):
        r += box(x0, x1, 15.8, 30, 268, 274) & tube(R_GLUE, 0, 250, 274)   # ledges under the servo tabs
    r -= box(-11.6, 11.6, 15, 28.0, 249, 275)                    # case
    r -= box(-16.6, 16.6, 15, 28.0, 249, 268)                    # tabs, hook, drop-in path from the front
    r -= tube(31.6, 0, 249, 262) & box(-1, 17, 15, 33, 249, 262)   # horn swing + hook
    for x in (-13.9, 13.9):
        r -= rod(x, LY, 0.8, 267, 275)                           # self-tapping servo screws
    return r


def latch_servo():
    """SG90: 22.7 x 12.2, 27 to case top, 30.3 to spline top, tabs 32.3 wide starting 17 up. Horn shown locked."""
    s = box(-11.35, 11.35, LY - 6.1, LY + 6.1, LCASE, LCASE + 27)
    s += box(-16.15, 16.15, LY - 6.1, LY + 6.1, LCASE + 7.5, LCASE + 10)
    s += rod(LX, LY, 2.4, LCASE - 3.3, LCASE)
    return s + rod(LX, LY, 3, 254.7, 256.5) + box(LX, LX + 9, LY - 2.5, LY + 2.5, 254.7, 256.5)


def body_tube():
    t = tube(TUBE_OD / 2, TUBE_ID / 2, NOSE_L, TUBE_AFT)
    for az in DIAG4:
        t -= radial(3.4, az, PIVOT_ST, 31, 34)                   # the 4 module screws
    for az in (60, 180, 300):
        t -= radial(2.0, az, 440, 31, 34)                        # baro vents
    return t - Rot(0, 0, 17 - 90) * box(-4, 4, 31, 34, 420, 448)  # USB-C, power switch, status LED


# ---- flight computer mount ----
BOARD_X, BOARD_ST = (21.3, -9.3), (404.7, 475.3)


def sled():
    s = tube(R_SLIDE, 0, 385, 390) + box(-28, 28, -1.5, 1.5, 390, 505)
    for x, b in itertools.product(BOARD_X, BOARD_ST):
        s += Pos(x, 4.0, st(b)) * Rot(90, 0, 0) * Cylinder(4, 5)
    for x, b in itertools.product(BOARD_X, BOARD_ST):
        s -= Pos(x, 3.3, st(b)) * Rot(90, 0, 0) * Cylinder(2.0, 6.5)   # M3 heat-set insert, 0.05 above to 6.55 deep
    for x in (-23, 23):
        s += box(x - 4.5, x + 4.5, -12.5, 0, 493, 505)
        s -= rod(x, -8, 2.0, 497, 506)                           # M3 insert, screw comes through the frame's front disc
    s += box(-9, 9, -7, -1, 434, 437)                            # battery front stop
    for x in (-11, 9.5):
        s += box(x, x + 1.5, -7, -1, 437, 447) + box(x, x + 1.5, -7, -1, 464, 490)
    for x in (-13.5, 11):
        s -= box(x, x + 2.5, -3, 3, 449, 462)                    # 12 mm velcro strap
    for x in (-6, 6):
        s -= rod(x, -20, 2, 384, 391)                            # shock cord tie
    return s - box(-20, -11, 12, 18, 384, 391)                   # latch servo plug


def pcb():
    """Real KiCad export: aft edge x=100, USB edge y=-60, board bottom z=0 -> aft at station 479, USB edge at X=25."""
    b = import_step(str(PCB_STEP))
    loc = Location(Plane(origin=(85, 6.5, -579), x_dir=(0, 0, 1), z_dir=(0, 1, 0)))
    return loc * Compound(children=[], obj=[s for s in b.solids()])


def battery():
    return box(-8.25, 8.25, -15.0, -1.6, 438, 499)               # 61 x 16.5 x 13.4 mm 2S 450


# ---- gimbal frame: one print = front disc + servo ribs + outer ring ----
def servo_holes(shaft_st):
    """Cut-out and screw pilots for an MG90S in a plate normal to X (pitch layout)."""
    fwd = shaft_st - 17.1
    c = box(-3, 4, SERVO_R - 6.4, SERVO_R + 6.4, fwd - 0.2, fwd + 23.0)
    for s in (fwd - 2.35, fwd + 22.8 + 2.35):                    # 27.5 spacing, estimate: drill to match the servo
        c += Pos(0, SERVO_R, st(s)) * Rot(0, 90, 0) * Cylinder(0.8, 8)
    return c


def gimbal_frame():
    f = tube(R_SLIDE, 29.36, 510, 614) + tube(R_SLIDE, 25.0, 614, 628) + tube(R_SLIDE, 0, 505, 510)
    for q in AXES4:
        f -= wedge(q + 10, q + 80, 60, 510, 584)                 # servo + pushrod access
    inside = tube(29.6, 0, 510, 575)
    f += box(-0.75, 2.25, -30, 30, 510, 575) & inside            # pitch servo plate
    f += box(-30, 30, -2.25, 0.75, 510, 575) & inside            # yaw servo plate
    f -= box(-2, 3, -25, -7, 517, 566) + box(-25, -7, -3, 2, 517, 566)   # lighten the halves without servos
    f += tube(22.3, 0, 572, 574.5)                               # blast shield, keeps burnout gas off the servos
    f -= servo_holes(PITCH_ST)
    f -= Rot(0, 0, -90) * Pos(0, 0, 0) * servo_holes(YAW_ST + 11.4)   # yaw servo is flipped end for end
    f -= box(-6, 12, 28, 34, 590, 614) + box(28, 34, -12, 6, 590, 614)  # arm + ball-link slots
    for az in (0, 180):                                          # X pivots: lip, bearing and screw head all from outside
        f -= radial(6.0, az, PIVOT_ST, 26.1, 33) + radial(5.0, az, PIVOT_ST, 24, 27)
    for s in (1, -1):
        f -= box(-4.2, 4.2, min(s * 24, s * 29.6), max(s * 24, s * 29.6), 613, 629)   # the pushrod arms slide in through these
    for az in (90, 270):
        f -= radial(6.4, az, PIVOT_ST, 29, 33)                   # Y pivot screws go in from outside, last
    for az in DIAG4:
        f -= radial(4.0, az, PIVOT_ST, 26.2, 33)                 # M3 heat-set inserts
    for x in (-23, 23):
        f -= rod(x, -8, 1.7, 504, 511)                           # sled screws
    return f - box(-21, -7, 8, 17, 504, 511)                     # servo plugs


def inner_ring():
    r = tube(23.5, 19.5, 615, 627)
    r += box(-3, 3, 19.5, 22.5, 605, 616) - tube(19.5, 0, 600, 630)
    r += box(-3, 3, 19.8, ARM_TIP, 605, 609)                       # pitch arm
    r -= Pos(0, ARM_R, st(ARM_ST)) * Rot(0, 90, 0) * Cylinder(0.8, 8)
    for az in (0, 180):
        r -= radial(2.5, az, PIVOT_ST, 18, 25)
    for az in (90, 270):
        r -= radial(6.0, az, PIVOT_ST, 20.8, 25) + radial(5.0, az, PIVOT_ST, 18, 22)
    return r


def motor_mount():
    m = tube(17.65, 14.65, 581, MOUNT_AFT) + tube(17.65, 10.0, 579, 581)
    for az in (90, 270):
        m += radial(6, az, PIVOT_ST, 16, 18.2)
    m += box(15.5, ARM_TIP, -3, 3, 605, 609)                       # yaw arm
    m += extrude(make_face(Polyline((17, 0, st(605)), (23, 0, st(605)), (17, 0, st(599)), close=True)), amount=3, both=True)
    m -= Pos(ARM_R, 0, st(ARM_ST)) * Rot(90, 0, 0) * Cylinder(0.8, 8)
    m -= tube(14.65, 0, 581, MOUNT_AFT + 1)
    for az in (90, 270):
        m -= radial(2.5, az, PIVOT_ST, 15.2, 19)
        m -= Rot(0, 0, az) * rod(16.15, 0, 0.8, MOUNT_AFT - 8, MOUNT_AFT + 1)
    return m


def retainer():
    r = tube(17.65, 12.0, MOUNT_AFT, MOUNT_AFT + 3)
    for az in (90, 270):
        r -= Rot(0, 0, az) * rod(16.15, 0, 1.1, MOUNT_AFT - 1, MOUNT_AFT + 4)
    return r


def mg90s(shaft_st, axis):
    """MG90S, shaft tangential, case centred on the chord. Returns (body without horn, shaft point, horn axis)."""
    B, C, A, D, t0 = 22.8, 28.4, 32.5, 12.4, -32.5 / 2
    fwd = shaft_st - (B - 5.7) if axis == "pitch" else shaft_st - 5.7
    s = box(t0, t0 + C, SERVO_R - D / 2, SERVO_R + D / 2, fwd, fwd + B)
    s += box(t0 + 18.5, t0 + 21.0, SERVO_R - D / 2, SERVO_R + D / 2, fwd - 4.65, fwd + B + 4.65)
    s += Pos(t0 + C + 2.05, SERVO_R, st(shaft_st)) * Rot(0, 90, 0) * Cylinder(2.4, 4.1)
    return Rot(0, 0, -90) * s if axis == "yaw" else s


def horn(axis, deg):
    """Horn at servo angle deg (0 = radially outward, + = ball moves forward). Returns (solid, ball centre)."""
    sh = PITCH_ST if axis == "pitch" else YAW_ST
    h = box(16.25, 17.75, -2.5, HORN_R + 2, -2.5, 2.5) + Pos(17, 0, 0) * Rot(0, 90, 0) * Cylinder(3.5, 1.5)
    loc = Pos(0, SERVO_R, st(sh)) * Rot(deg, 0, 0)
    a = math.radians(deg)
    b = (17.0, SERVO_R + HORN_R * math.cos(a), st(sh) + HORN_R * math.sin(a))
    if axis == "yaw":
        return Rot(0, 0, -90) * loc * h, (b[1], -b[0], b[2])
    return loc * h, b


ARM_BALL = {"pitch": (4.0, ARM_R, st(ARM_ST)), "yaw": (ARM_R, -4.0, st(ARM_ST))}


def fin_can():
    c = tube(34.8, 33.2, 610, 700)
    for az in (30, 150, 270):
        tip_r, tip_s = 34.8 + FIN_SPAN, 620 + FIN_SWEEP
        prof = [(34.0, 620), (tip_r, tip_s), (tip_r, tip_s + FIN_TIP), (34.0, 620 + FIN_ROOT)]
        c += Rot(0, 0, az) * extrude(make_face(Polyline(*[(r, 0, st(s)) for r, s in prof], close=True)), amount=FIN_T / 2, both=True)
    c += box(-2.5, 2.5, 34, 37, 645, 695) + rod(0, 39.6, 5.2, 645, 695)
    c -= rod(0, 39.6, 3.5, 640, 700)                             # 1/4 in launch rod
    for az in DIAG4:
        c -= radial(3.4, az, PIVOT_ST, 32, 40)
    return c - tube(33.2, 0, 600, 701)


def fwd_lug():
    l = box(-5, 5, 30, 37, 300, 330) + rod(0, 39.6, 5.2, 300, 330)
    return l - rod(0, 39.6, 3.5, 299, 331) - tube(TUBE_OD / 2 + 0.1, 0, 299, 331)


def bearing(az, r0):
    return radial(6, az, PIVOT_ST, r0, r0 + 2.5) - radial(3, az, PIVOT_ST, r0 - 1, r0 + 4)


def spacer(az, r0):
    return radial(4.5, az, PIVOT_ST, r0, r0 + 2.6) - radial(3.1, az, PIVOT_ST, r0 - 1, r0 + 4)


def pivot_screw(az, seat, length):
    return radial(2.4, az, PIVOT_ST, seat - length, seat) + radial(5.5, az, PIVOT_ST, seat, seat + 3)


# ---- build ----
static = {"nose": nose(), "nose_base": nose_base(), "latch_ring": latch_ring(), "latch_servo": latch_servo(),
          "body_tube": body_tube(), "fwd_lug": fwd_lug(), "fc_sled": sled(), "flight_computer": pcb(), "battery": battery(),
          "gimbal_frame": gimbal_frame(), "pitch_servo": mg90s(PITCH_ST, "pitch"), "yaw_servo": mg90s(YAW_ST, "yaw"),
          "bearing_x1": bearing(0, 26.1), "bearing_x2": bearing(180, 26.1), "fin_can": fin_can()}
inner = {"inner_ring": inner_ring(), "bearing_y1": bearing(90, 20.8), "bearing_y2": bearing(270, 20.8),
         "spacer_x1": spacer(0, 23.5), "spacer_x2": spacer(180, 23.5),
         "screw_x1": pivot_screw(0, 28.6, 10), "screw_x2": pivot_screw(180, 28.6, 10)}
mount = {"motor_mount": motor_mount(), "retainer": retainer(),
         "motor": tube(MOTOR_D / 2, 0, MOTOR_FWD, MOUNT_AFT),
         "spacer_y1": spacer(90, 18.2), "spacer_y2": spacer(270, 18.2),
         "screw_y1": pivot_screw(90, 23.3, 8), "screw_y2": pivot_screw(270, 23.3, 8)}


def locs(pitch, yaw):
    a, b = Pos(0, 0, st(PIVOT_ST)), Pos(0, 0, PIVOT_ST)
    return a * Rot(pitch, 0, 0) * b, a * Rot(pitch, 0, 0) * Rot(0, yaw, 0) * b


def move_pt(loc, p):
    q = (loc * Pos(*p)).position
    return (q.X, q.Y, q.Z)


ROD_L = {a: math.dist(horn(a, 0)[1], ARM_BALL[a]) for a in ARM_BALL}


def servo_angle(axis, pitch, yaw):
    """Servo angle that puts the fixed-length pushrod on the moved arm ball (bisection)."""
    li, lm = locs(pitch, yaw)
    target = move_pt(li if axis == "pitch" else lm, ARM_BALL[axis])
    f = lambda d: math.dist(horn_ball(axis, d), target) - ROD_L[axis]
    lo, hi = -60.0, 60.0
    assert f(lo) * f(hi) < 0, f"{axis} linkage cannot reach {pitch},{yaw}"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(lo) * f(mid) > 0 else (lo, mid)
    return lo, target


def horn_ball(axis, d):
    a, sh = math.radians(d), (PITCH_ST if axis == "pitch" else YAW_ST)
    b = (17.0, SERVO_R + HORN_R * math.cos(a), st(sh) + HORN_R * math.sin(a))
    return (b[1], -b[0], b[2]) if axis == "yaw" else b


def pushrod(p0, p1):
    v = Vector(p1) - Vector(p0)
    c = Location(Plane(origin=p0, z_dir=v)) * Cylinder(1.0, v.length, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return c + Pos(*p0) * Sphere(2.0) + Pos(*p1) * Sphere(2.0)


def pose(pitch, yaw):
    li, lm = locs(pitch, yaw)
    g = {**{k: li * v for k, v in inner.items()}, **{k: lm * v for k, v in mount.items()}}
    for a in ("pitch", "yaw"):
        d, target = servo_angle(a, pitch, yaw)
        g[f"{a}_horn"], ball = horn(a, d)
        g[f"{a}_rod"] = pushrod(ball, target)
    return g


# parts that touch or thread together on purpose
MATES = [{"pitch_rod", "pitch_horn"}, {"yaw_rod", "yaw_horn"}, {"pitch_rod", "inner_ring"}, {"yaw_rod", "motor_mount"},
         {"pitch_horn", "pitch_servo"}, {"yaw_horn", "yaw_servo"}]


def bb_gap(a, b):
    A, B = a.bounding_box(), b.bounding_box()
    return max(max(getattr(A.min, c) - getattr(B.max, c), getattr(B.min, c) - getattr(A.max, c)) for c in "XYZ")


def overlap(a, b):
    if bb_gap(a, b) > 0:
        return 0.0
    r = a & b
    return 0.0 if r is None else sum(s.volume for s in r.solids())


def assembly_check(g):
    """Walk the real build order: motor mount turned -90 deg into the ring, both up the tail, turn it back, Y pivots from outside."""
    fr, ring, mount = g["gimbal_frame"], g["inner_ring"], g["motor_mount"]
    turned = Rot(0, 0, -90) * mount
    steps = [(f"mount into ring {d}", Pos(0, 0, d) * turned, ring) for d in range(0, 125, 4)]
    steps += [(f"{n} up the tail {d}", Pos(0, 0, -d) * o, fr) for d in range(0, 132, 3) for n, o in (("ring", ring), ("mount", turned))]
    steps += [(f"mount turned {a}", Rot(0, 0, a) * mount, o) for a in range(-90, 1, 10) for o in (fr, ring)]
    steps += [(f"{n} from outside {d}", Pos(0, d * (1 if n[-1] == "1" else -1), 0) * g[n], fr)
              for d in range(0, 16, 2) for n in ("spacer_y1", "spacer_y2", "bearing_y1", "bearing_y2", "screw_y1", "screw_y2")]
    hits = [(n, round(v, 2)) for n, a, b in steps if (v := overlap(a, b)) > 0.01]
    assert not hits, f"can't be assembled: {hits}"
    print("assembly order: every step clears")


def report():
    bad = []
    every = {**static, **pose(0, 0)}
    for n, s in every.items():
        assert n in ("flight_computer",) or len(s.solids()) == 1, f"{n} is {len(s.solids())} pieces"
    for (na, a), (nb, b) in itertools.combinations(every.items(), 2):
        v = overlap(a, b)
        if v > 0.05 and {na, nb} not in MATES:
            bad.append((na, nb, round(v, 2)))
    print("static overlaps mm^3:", bad or "none")
    assembly_check(every)

    fixed = ["gimbal_frame", "pitch_servo", "yaw_servo", "body_tube"]
    moving = ["inner_ring", "motor_mount", "retainer", "screw_x1", "screw_x2", "screw_y1", "screw_y2", "pitch_horn", "pitch_rod", "yaw_horn", "yaw_rod"]
    pairs = [(m, f) for m in moving for f in fixed] + [("motor_mount", "inner_ring"), ("motor_mount", "pitch_rod"),
             ("inner_ring", "yaw_rod"), ("motor_mount", "yaw_rod"), ("motor_mount", "screw_x1"), ("motor_mount", "screw_x2"), ("yaw_rod", "pitch_servo"),
             ("pitch_rod", "yaw_rod"), ("yaw_horn", "pitch_servo"), ("pitch_horn", "yaw_servo")]
    skip = [{"screw_x1", "gimbal_frame"}, {"screw_x2", "gimbal_frame"}] + MATES      # head turns inside its own pocket
    poses = [(p * HARD, y * HARD) for p in (-1, 0, 1) for y in (-1, 0, 1)]
    worst = {}
    for p in poses:
        g = {**static, **pose(*p)}
        for a, b in pairs:
            if {a, b} in skip or bb_gap(g[a], g[b]) > 3:
                continue
            d = -1.0 if overlap(g[a], g[b]) > 0.01 else g[a].distance_to(g[b])
            if d < worst.get((a, b), (9e9,))[0]:
                q = g[a].closest_points(g[b])[0] if d > 0 else Vector()
                worst[(a, b)] = (d, p, f"x {q.X:.1f} y {q.Y:.1f} st {-q.Z:.0f}")
    print(f"\ngimbal sweep, +-{HARD} deg both axes and corners, smallest gaps (mm):")
    for k, (d, p, w) in sorted(worst.items(), key=lambda kv: kv[1][0])[:14]:
        print(f"  {d:6.2f}  {k[0]} / {k[1]}  at {p}, {w}")

    print("\nlinkage:")
    for a in ("pitch", "yaw"):
        ang = [servo_angle(a, *((d, 0) if a == "pitch" else (0, d)))[0] for d in (-HARD, -SOFT, 0, SOFT, HARD)]
        cross = max(abs(servo_angle(a, p, y)[0] - servo_angle(a, *((p, 0) if a == "pitch" else (0, y)))[0])
                    for p in (-SOFT, SOFT) for y in (-SOFT, SOFT))
        v = Vector(ARM_BALL[a]) - Vector(horn_ball(a, 0))
        print(f"  {a}: rod {ROD_L[a]:.1f} mm ball to ball, {math.degrees(math.acos(abs(v.Z) / v.length)):.1f} deg off axis; "
              f"servo at -7/-5/0/5/7 deg gimbal = {', '.join(f'{x:.1f}' for x in ang)}; cross-coupling {cross:.2f} servo deg")
        assert max(map(abs, ang)) < 45
    sm = min(v[0] for v in worst.values())
    assert not bad and sm >= MIN_GAP, f"fit check failed, smallest gap {sm:.2f}"
    print(f"\nPASS: no overlaps, smallest moving gap {sm:.2f} mm (limit {MIN_GAP})")


# ---- mass, CG, stability (Barrowman) ----
PRINT = {"nose": ("pla", 1.0), "nose_base": ("pla", .7), "latch_ring": ("petg", .7), "fwd_lug": ("pla", 1.0), "fc_sled": ("pla", .7),
         "gimbal_frame": ("petg", .8), "inner_ring": ("petg", 1.0), "motor_mount": ("pacf", 1.0), "retainer": ("pacf", 1.0), "fin_can": ("pla", .9)}
DENS = {"pla": 1.24, "petg": 1.27, "pacf": 1.2}                  # second number above = share of solid after infill, estimate
BOUGHT = {"body_tube": (60, 450), "latch_servo": (9, 271), "flight_computer": (20, 440), "battery": (31, 468), "pitch_servo": (13.4, 555),
          "yaw_servo": (13.4, 528), "chute": (28, 310), "cord_spring": (25, 360), "wires_glue_screws": (30, 560), "motor": (84, 638)}


def mass_report():
    allp = {**static, **pose(0, 0)}
    rows = [(n, allp[n].volume / 1000 * DENS[m] * k, -allp[n].center().Z) for n, (m, k) in PRINT.items()] + \
           [(n, g, s) for n, (g, s) in BOUGHT.items()]
    M = sum(r[1] for r in rows)
    cg = sum(r[1] * r[2] for r in rows) / M
    print("\nmass (g, estimate):", ", ".join(f"{n} {g:.0f}" for n, g, _ in rows))
    d = TUBE_OD
    cr, ct, s, sweep, R = FIN_ROOT, FIN_TIP, FIN_SPAN, FIN_SWEEP, 34.8
    lm = math.hypot(s, sweep + ct / 2 - cr / 2)
    cnf = (1 + R / (s + R)) * (4 * 3 * (s / d) ** 2) / (1 + math.sqrt(1 + (2 * lm / (cr + ct)) ** 2))
    xf = 620 + sweep / 3 * (cr + 2 * ct) / (cr + ct) + (cr + ct - cr * ct / (cr + ct)) / 6
    cp = (2 * 0.466 * NOSE_L + cnf * xf) / (2 + cnf)
    print(f"liftoff {M:.0f} g, CG station {cg:.0f}, CP station {cp:.0f} -> stability {(cp - cg) / d:.2f} calibers with E16-0 loaded")
    assert (cp - cg) / d >= 1.0, "not stable enough for the finned first flight"


COL = {"nose": 0xE8591C, "nose_base": 0xE8591C, "fin_can": 0xE8591C, "body_tube": 0xF2F2F2, "fwd_lug": 0xE8591C, "fc_sled": 0x8A97A6,
       "flight_computer": 0x1B7A3D, "battery": 0x2B59C3, "gimbal_frame": 0xE0B020, "inner_ring": 0xC23B3B, "motor_mount": 0x4A4F57,
       "retainer": 0x4A4F57, "motor": 0x9C7A4A, "latch_ring": 0x8A97A6}


if __name__ == "__main__":
    report()
    mass_report()
    if "--no-export" not in sys.argv:
        OUT.mkdir(exist_ok=True)
        allp = {**static, **pose(0, 0)}
        for n, s in allp.items():
            s.label = n
            s.color = Color(COL.get(n, 0x3C6EA5 if "servo" in n else 0xB8BCC2))
            export_step(s, str(OUT / f"{n}.step"))
        export_step(Compound(label="TVC Rocket v2", children=list(allp.values())), str(OUT / "tvc_v2_assembly.step"))
        (OUT / "stl").mkdir(exist_ok=True)
        for n, (mat, _) in PRINT.items():
            export_stl(allp[n], str(OUT / "stl" / f"{n}_{mat}.stl"))
        export_stl(spacer(0, 23.5), str(OUT / "stl" / "pivot_spacer_x4_petg.stl"))
        (OUT / "render").mkdir(exist_ok=True)
        for n, s in allp.items():
            export_stl(s, str(OUT / "render" / f"{n}.stl"))
        print("exported to", OUT)

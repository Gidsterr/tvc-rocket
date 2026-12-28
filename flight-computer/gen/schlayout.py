"""Hand placement for the schematic. Units: u = 2.54 mm, relative to each block's corner.
parts: ref -> (x, y, rotation, options)   options: "m" mirror left-right, "b" text below (horizontal 2-pin parts)
terms: (net, x, y, direction, [member refs])  a label (or power symbol) the listed parts wire to;
       without members it joins every pin of that net in the block.
nowire: nets whose pins each get their own label instead of a wire."""
PAPER = "A3"
FLAGS_AT = (99, 86)
BLOCKS = {}

BLOCKS["1  BATTERY INPUT"] = dict(at=(5, 5), size=(47, 20), parts={
    "J1": (3, 7, 180), "Q1": (11, 7, 90), "R1": (16, 7.5), "C1": (19.5, 7.5), "Q2": (25, 7, 90, "m"),
    "R2": (16, 12.5), "SW1": (23, 14), "J2": (8, 14, 180), "D1": (31, 7.5, 270),
    "R3": (36, 7.5), "R4": (36, 10.5), "C2": (39.5, 10.5), "TP3": (33.5, 5),
}, terms=[("VBAT_SW", 41, 6, "R"), ("VBAT_SENSE", 41.5, 9, "R")],
    notes=[(1, 1.2, "Back-to-back P-FETs: reverse-polarity protection + soft power switch."),
           (20, 16.6, "Switch closed = gates pulled low = ON")])

BLOCKS["2  SERVO SUPPLY 5 V / 3 A"] = dict(at=(54, 5), size=(48, 20), parts={
    "C3": (4, 8.5), "C4": (7.5, 8.5), "R7": (10.5, 8.5), "U5": (16, 8), "C5": (23, 8, 90, "b"), "L1": (27, 7, 90),
    "R5": (30, 8.5), "R6": (30, 11.5), "C6": (33, 8.5), "C7": (36.5, 8.5), "C8": (40, 8.5), "TP2": (45, 7),
}, terms=[("VBAT_SW", 2.5, 7, "L"), ("+5V", 43, 6, "U", ["L1", "R5", "C6", "C7", "C8", "TP2"])],
    notes=[(1, 1.2, "TPS563201 buck, fed straight from the switched battery."),
           (20, 16.6, "Vout = 0.768 V x (1 + 54.9k / 10k) = 4.98 V")])

BLOCKS["3  LOGIC SUPPLY 3.3 V"] = dict(at=(104, 5), size=(54, 20), parts={
    "D2": (6, 7, 180), "Q3": (9, 12, 90), "C9": (13, 8.5), "C10": (16.5, 8.5), "R11": (19.5, 8.5), "U6": (25, 8),
    "C11": (32, 8, 90, "b"), "L2": (36, 7, 90), "R9": (39, 8.5), "R10": (39, 11.5), "C12": (42, 8.5), "C13": (45.5, 8.5),
    "TP1": (51, 7),
}, terms=[("VBAT_SW", 3, 7, "L"), ("+3V3", 49, 6, "U", ["L2", "R9", "C12", "C13", "TP1"])],
    notes=[(1, 1.2, "Battery (via D2) or USB (via Q3, on when battery is off) into TPS563208."),
           (20, 16.6, "Vout = 0.768 V x (1 + 33.2k / 10k) = 3.32 V")])

BLOCKS["4  MCU + USB"] = dict(at=(5, 27), size=(69, 35), parts={
    "U1": (23, 18), "C16": (27.5, 4.5), "C15": (31, 4.5),
    "R16": (12, 6.5), "C17": (5, 10.5), "SW3": (2, 11, 270), "SW2": (9, 13, 270),
    "R17": (32, 9, 90), "TP5": (35, 9), "TP6": (37.5, 10),
    "R14": (37, 13, 270), "R15": (37, 14, 270, "b"), "U7": (43, 13), "C14": (46, 9.5),
    "R12": (51, 10, 270), "R13": (51, 11, 270, "b"), "J9": (60, 14, 0, "m"),
}, terms=[("+3V3", 23, 2, "U", ["U1", "C15", "C16"]), ("GND", 48.5, 11, "D", ["R12", "R13"]),
          ("VBUS", 43, 7, "U", ["J9", "C14", "U7"])],
    notes=[(36, 27.5, "IO47/IO48 drive the pyro gates: no power-up"), (36, 28.6, "glitches on these pins (Espressif)."),
           (36, 30.2, "IO46 strap: LED to GND keeps it low at boot.")])

BLOCKS["5  SENSORS (filtered 3.3 V)"] = dict(at=(76, 27), size=(60, 23), parts={
    "FB1": (6, 4, 90), "C18": (9, 5.5), "U2": (23, 13), "R18": (15, 8.5), "R19": (7, 9.5),
    "C19": (27, 5.5), "C20": (30, 5.5), "C21": (33, 5.5), "C22": (36, 5.5), "R20": (35, 13.5),
    "U3": (47, 13),
}, terms=[("GND", 54, 11, "R", ["U3"]), ("ACC_CS", 14, 10, "L"), ("GYRO_CS", 6, 11, "L"), ("BARO_CS", 34, 15, "L")],
    nowire=("SPI_SCK", "SPI_MOSI", "SPI_MISO"),
    notes=[(40, 1.2, "BMI088 IMU + BMP390 barometer, SPI mode.")])

BLOCKS["6  LOG FLASH"] = dict(at=(76, 52), size=(29, 19), parts={
    "U4": (20, 10), "C23": (25, 5.5), "R21": (12, 5.5), "R22": (3, 9.5),
}, terms=[("+3V3", 20, 3, "U", ["U4", "C23"]), ("FLASH_CS", 10, 7, "L")])

_sv = {}
for _i, (_cx, _cy) in enumerate([(0, 0), (22, 0), (0, 6), (22, 6)], 1):
    _sv["R%d" % (22 + _i)] = (_cx + 9, _cy + 5, 90)
    _sv["J%d" % (3 + _i)] = (_cx + 18, _cy + 4)
BLOCKS["7  SERVO OUTPUTS"] = dict(at=(107, 52), size=(45, 16), parts=_sv)

_py = {"J3": (4, 5, 180), "R37": (13, 5.5), "D4": (13, 8.5, 90), "R35": (19, 5.5), "R36": (19, 9.5), "C28": (22.5, 9.5), "J8": (37, 18)}
_pt = [("ARM_SENSE", 25, 8, "R")]
for _i, (_q, _rs, _rp, _cg, _ra, _rb, _cc) in enumerate([("Q4", "R27", "R29", "C24", "R31", "R32", "C26"), ("Q5", "R28", "R30", "C25", "R33", "R34", "C27")]):
    _cy = 12 + 10 * _i
    _py.update({_rs: (7, _cy + 6, 90), _rp: (10, _cy + 7.5), _cg: (13.5, _cy + 7.5), _q: (18, _cy + 6),
                _ra: (23, _cy + 3, 90), _rb: (26, _cy + 4.5), _cc: (29.5, _cy + 4.5)})
    _pt.append(("CONT%d" % (_i + 1), 32, _cy + 3, "R"))
BLOCKS["8  PYRO"] = dict(at=(5, 64), size=(44, 37), parts=_py, terms=_pt,
    notes=[(9, 1.2, "Arm jumper feeds the pyro rail. ARMED LED is on that rail, not firmware."),
           (2, 33.8, "Gates: 10k + 100n filter, 100k pulldown (off at boot).")])

BLOCKS["9  BUZZER, LED, EXPANSION"] = dict(at=(51, 73), size=(46, 26), parts={
    "C29": (9, 6.5), "D3": (14, 6.5, 270), "BZ1": (20, 6), "Q6": (16, 12), "R38": (9, 12, 90), "R39": (12, 13.5),
    "R40": (9, 20, 90), "D5": (14, 20, 180, "b"),
    "J10": (40, 9), "R41": (32, 8.5), "R42": (28.5, 9.5),
    "TP4": (24, 18), "H1": (30, 19), "H2": (33, 19), "H3": (36, 19), "H4": (39, 19),
}, terms=[("+3V3", 11, 4, "U", ["BZ1", "D3", "C29"]), ("EXP_SDA", 26.5, 10, "L"), ("EXP_SCL", 26.5, 11, "L")])

"""Build tvc_fc.kicad_pcb from the schematic netlist + place.py (run with KiCad's python).
Stages: python pcb.py place | route_in | finish"""
import os, sys, json
import pcbnew
from pcbnew import FromMM, VECTOR2I
from sexpr import parse, find, findall
import place, fpinfo

PROJ = r"D:\Claude\TVCRocket\kicad\tvc_fc"
PCB = os.path.join(PROJ, "tvc_fc.kicad_pcb")
OX, OY, L, W = place.OX, place.OY, place.L, place.W
HI = ["+5V", "SW5", "VBAT_RAW", "VBAT_MID", "VBAT_SW", "VPYRO", "PYRO1_N", "PYRO2_N"]
MID = ["+3V3", "VSYS", "VBUS", "SW3", "3V3_S", "GND", "BUZ_N"]


def P(x, y):
    return VECTOR2I(FromMM(OX + x), FromMM(OY + y))


def write_project():
    def nc(name, w, cl, vd=0.5, vh=0.25):
        return {"name": name, "clearance": cl, "track_width": w, "via_diameter": vd, "via_drill": vh, "microvia_diameter": 0.3,
                "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "bus_width": 12,
                "wire_width": 6, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": 0 if name != "Default" else 2147483647}
    pro = {"meta": {"filename": "tvc_fc.kicad_pro", "version": 3},
           "board": {"design_settings": {"rules": {
               "min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.45, "min_via_annular_width": 0.1,
               "min_through_hole_diameter": 0.2, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25,
               "min_hole_to_hole": 0.5, "min_silk_clearance": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.08,
               "solder_mask_to_copper_clearance": 0.0, "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1,
               "min_resolved_spokes": 1, "min_connection": 0.0, "use_height_for_length_calcs": True},
               "track_widths": [0.0, 0.2, 0.3, 0.5, 0.8, 1.2], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.5, "drill": 0.25}],
               "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore", "silk_overlap": "ignore",
                                   "silk_over_copper": "ignore", "silk_edge_clearance": "ignore", "text_height": "ignore", "text_thickness": "ignore"}}},
           "net_settings": {"classes": [nc("Default", 0.2, 0.15), nc("Power", 0.4, 0.15), nc("PowerHi", 0.6, 0.15)],
                            "meta": {"version": 4},
                            "netclass_patterns": [{"netclass": "PowerHi", "pattern": "/" + n if not n.startswith("+") else n} for n in HI]
                                                 + [{"netclass": "PowerHi", "pattern": n} for n in HI]
                                                 + [{"netclass": "Power", "pattern": n} for n in MID] + [{"netclass": "Power", "pattern": "/" + n} for n in MID]},
           "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []}, "sheets": [], "text_variables": {}}
    json.dump(pro, open(os.path.join(PROJ, "tvc_fc.kicad_pro"), "w"), indent=1)


def read_netlist():
    t = parse(open(os.path.join(PROJ, "tvc_fc.net"), encoding="utf-8").read())
    comps = {}
    for c in findall(find(t, "components"), "comp"):
        ref = str(find(c, "ref")[1])
        props = {str(p[1][1]): str(p[2][1]) for p in findall(c, "property")}
        ts = find(c, "tstamps")
        comps[ref] = dict(value=str(find(c, "value")[1]), fp=str(find(c, "footprint")[1]), uuid=str(ts[1]), props=props)
    pins = {}
    for n in findall(find(t, "nets"), "net"):
        name = str(find(n, "name")[1])
        for node in findall(n, "node"):
            pins[(str(find(node, "ref")[1]), str(find(node, "pin")[1]))] = name
    return comps, pins


def add_zone(board, net, layer, pts, prio=0, name="", clearance=0.25, thermal=True):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    if net:
        z.SetNetCode(board.GetNetcodeFromNetname(net))
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(FromMM(OX + x), FromMM(OY + y))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(FromMM(clearance))
    z.SetMinThickness(FromMM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
    z.SetThermalReliefGap(FromMM(0.25)); z.SetThermalReliefSpokeWidth(FromMM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if name:
        z.SetZoneName(name)
    board.Add(z)
    return z


def add_keepout(board, layers, pts, name, tracks=True, vias=True, pour=True):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowZoneFills(pour)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(FromMM(OX + x), FromMM(OY + y))
    z.SetZoneName(name)
    board.Add(z)


def line(board, x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetLayer(layer); s.SetWidth(FromMM(w)); board.Add(s)


def arc(board, cx, cy, sx, sy, deg):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetCenter(P(cx, cy)); s.SetStart(P(sx, sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(deg, pcbnew.DEGREES_T))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1)); board.Add(s)


def text(board, s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0, thick=0.15):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(thick))
    t.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    if layer in (pcbnew.B_SilkS, pcbnew.B_Cu):
        t.SetMirrored(True)
    board.Add(t)


def stage_place():
    write_project()
    comps, pins = read_netlist()
    if os.path.exists(PCB):
        os.remove(PCB)
    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(4)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER); board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    board.SetLayerName(pcbnew.In1_Cu, "In1.Cu"); board.SetLayerName(pcbnew.In2_Cu, "In2.Cu")
    bds = board.GetDesignSettings()
    bds.m_SolderMaskExpansion = FromMM(0.05)
    bds.SetBoardThickness(FromMM(1.6))
    nets = {}
    for name in sorted(set(pins.values())):
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni
    missing = []
    for ref, c in comps.items():
        if ref not in place.PL:
            missing.append(ref); continue
        fp = fpinfo.load(c["fp"])
        fp.SetReference(ref); fp.SetValue(c["value"])
        x, y, rot = place.PL[ref]
        fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH("/" + c["uuid"]))
        for k in ("LCSC Part #", "LCSC verified"):
            if c["props"].get(k):
                try:
                    f = pcbnew.PCB_FIELD(fp, pcbnew.FIELD_T_USER, k); f.SetText(c["props"][k]); f.SetVisible(False); f.SetLayer(pcbnew.F_Fab); fp.Add(f)
                except Exception as e:
                    pass
        for pad in fp.Pads():
            n = pins.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(nets[n])
        small = ref[0] in "RC" and ref != "C8" or ref.startswith(("TP", "FB", "H"))
        fp.Reference().SetVisible(not small)
        fp.Reference().SetTextSize(VECTOR2I(FromMM(0.8), FromMM(0.8))); fp.Reference().SetTextThickness(FromMM(0.12))
        board.Add(fp)
    if missing:
        print("NOT PLACED:", missing)
    # outline with 1.5 mm corner radius
    r = 1.5
    line(board, r, 0, L - r, 0); line(board, L, r, L, W - r); line(board, L - r, W, r, W); line(board, 0, W - r, 0, r)
    arc(board, r, r, 0, r, 90); arc(board, L - r, r, L - r, 0, 90); arc(board, L - r, W - r, L, W - r, 90); arc(board, r, W - r, r, W, 90)
    pcbnew.SaveBoard(PCB, board)
    print("placed", len(comps) - len(missing), "footprints; nets:", len(nets))


def stage_route_in():
    board = pcbnew.LoadBoard(PCB)
    full = [(0.0, 0.0), (L, 0.0), (L, W), (0.0, W)]
    add_zone(board, "GND", pcbnew.In1_Cu, full, 0, "GND plane L2", 0.25, thermal=False)
    add_zone(board, "GND", pcbnew.In2_Cu, full, 0, "GND plane L3", 0.25, thermal=False)
    # Bosch: nothing on the top layer under the barometer (the IMU footprint already carries its own keepout)
    x, y, _ = place.PL["U3"]
    add_keepout(board, [pcbnew.F_Cu], [(x - 0.45, y - 0.45), (x + 0.45, y - 0.45), (x + 0.45, y + 0.45), (x - 0.45, y + 0.45)], "baro no-go")
    pcbnew.SaveBoard(PCB, board)
    board = pcbnew.LoadBoard(PCB)
    ok = pcbnew.ExportSpecctraDSN(board, os.path.join(PROJ, "out", "tvc_fc.dsn"))
    print("DSN export:", ok)


def stage_route():
    import router, time
    def width(net):
        n = net.lstrip("/")
        return 0.6 if n in HI else (0.4 if n in MID else 0.2)
    write_project()
    board = pcbnew.LoadBoard(PCB)
    x, y, _ = place.PL["U3"]
    add_keepout(board, [pcbnew.F_Cu], [(x - 0.45, y - 0.45), (x + 0.45, y - 0.45), (x + 0.45, y + 0.45), (x - 0.45, y + 0.45)], "baro no-go")
    # reviewer rule: nothing but ground under the buck inductors (noisy), and no via at the 5 V buck input pin
    for ref in ("L1", "L2"):
        x, y, _ = place.PL[ref]
        add_keepout(board, [pcbnew.B_Cu], [(x - 2.7, y - 2.6), (x + 2.7, y - 2.6), (x + 2.7, y + 2.6), (x - 2.7, y + 2.6)], ref + " no routing under inductor", pour=False)
        add_keepout(board, [pcbnew.F_Cu], [(x - 0.9, y - 2.6), (x + 0.9, y - 2.6), (x + 0.9, y + 2.6), (x - 0.9, y + 2.6)], ref + " no routing between pads", pour=False)
    x, y, _ = place.PL["U5"]
    add_keepout(board, [pcbnew.F_Cu, pcbnew.B_Cu], [(x - 2.2, y + 0.4), (x + 0.3, y + 0.4), (x + 0.3, y + 2.4), (x - 2.2, y + 2.4)], "no via at buck input", tracks=False, pour=False)
    r = router.Router(board, OX, OY, L, W)
    r.load(under_module=(place.XM - 5.9, place.YM - 4.9, L, place.YM + 1.9))
    def hpwl(net):
        ps = r.pads[net]
        return (max(p["c"][0] for p in ps) - min(p["c"][0] for p in ps)) + (max(p["c"][1] for p in ps) - min(p["c"][1] for p in ps))
    PLANES = ("GND", "+3V3")
    nets = [n for n in r.pads if len(r.pads[n]) > 1 and n not in PLANES]
    nets.sort(key=lambda n: (0 if width(n) == 0.6 else 1, hpwl(n)))
    k = sum(1 for n in nets if width(n) == 0.6)
    # hand-made staggered escape for the BMI088 top pin row (0.5 mm pitch: GND vias cannot sit between straight neighbours)
    ux, uy, _ = place.PL["U2"]
    cx, cy = int(round(ux * 10)), int(round(uy * 10))
    T = cy - 13
    r.prefix("GND", [(cx - 10, T), (cx - 10, T - 6), (cx - 14, T - 10)], end_via=True)                      # pin 2
    r.prefix("3V3_S", [(cx - 5, T), (cx - 5, T - 6), (cx - 8, T - 9), (cx - 8, T - 19)])                      # pin 3
    r.prefix("GND", [(cx, T), (cx, T - 13)], end_via=True)                                                   # pin 4
    r.prefix("/GYRO_CS", [(cx + 5, T), (cx + 5, T - 6), (cx + 8, T - 9), (cx + 8, T - 19)])                  # pin 5
    r.prefix("GND", [(cx + 15, T), (cx + 15, T - 4), (cx + 19, T - 8)], end_via=True)                        # pin 7
    r.prefix("GND", [(cx + 10, T), (cx + 10, T - 4), (cx + 15, T - 4)])                                      # pin 6 -> 7
    bx, by = int(round(place.PL["U3"][0] * 10)), int(round(place.PL["U3"][1] * 10))   # baro: join its two right-side ground pins
    r.prefix("GND", [(bx + 8, by), (bx + 12, by), (bx + 12, by + 11)], end_via=True)
    r.prefix("GND", [(bx + 8, by + 5), (bx + 12, by + 5)])
    Bt = cy + 13   # bottom pin row: each signal gets its own staggered via so nothing is trapped
    r.prefix("/SPI_MISO", [(cx - 15, Bt), (cx - 15, Bt + 4), (cx - 23, Bt + 12)], end_via=True)                                 # pin 15
    r.prefix("/ACC_CS", [(cx - 10, Bt), (cx - 10, Bt + 8), (cx - 14, Bt + 12), (cx - 14, Bt + 19)], end_via=True)                # pin 14
    r.prefix("/GYRO_INT", [(cx, Bt), (cx, Bt + 8), (cx - 3, Bt + 11)], end_via=True)                                             # pin 12
    r.prefix("3V3_S", [(cx + 5, Bt), (cx + 5, Bt + 14), (cx + 7, Bt + 16), (cx + 7, Bt + 20)], end_via=True)                     # pin 11
    r.prefix("/SPI_MISO", [(cx + 10, Bt), (cx + 10, Bt + 7), (cx + 14, Bt + 11), (cx + 14, Bt + 12)], end_via=True)              # pin 10
    r.prefix("/SPI_MOSI", [(cx + 15, Bt), (cx + 15, Bt + 4), (cx + 23, Bt + 12), (cx + 23, Bt + 18)], end_via=True)              # pin 9
    # USB D+/D-: laid by hand on the top layer, no vias: connector -> through the ESD chip -> 22R -> module
    r.prefix("/USB_DN_C", [(512, 70), (512, 61), (522, 61), (522, 88), (526, 92), (557, 92)])
    r.prefix("/USB_DN_C", [(557, 92), (566, 92), (570, 88), (597, 88), (600, 85), (603, 85)])
    r.prefix("/USB_DP_C", [(508, 70), (508, 83), (518, 83), (518, 70)])
    r.prefix("/USB_DP_C", [(518, 83), (518, 106), (523, 111), (557, 111)])
    r.prefix("/USB_DP_C", [(557, 111), (566, 111), (569, 108), (572, 108)])
    r.prefix("/USB_DN", [(613, 85), (613, 97)])
    r.prefix("/USB_DP", [(572, 98), (572, 95), (575, 92), (600, 92), (600, 97)])
    # 5 V buck input: battery -> C3 -> VIN pin, laid by hand. The VIN pin is then hidden from the router so every
    # other VBAT_SW branch (pyro, 3V3 path, sense) starts at or before the input capacitor, never at the pin.
    r.prefix("VBAT_SW", [(214, 230), (214, 235), (234, 255)], w=0.6)
    r.pads["VBAT_SW"] = [p for p in r.pads["VBAT_SW"] if not (p["ref"] == "U5" and p["num"] == "3")]
    HAND = ("/USB_DN_C", "/USB_DP_C", "/USB_DN", "/USB_DP")
    # pyro gate pins on the module end: give each an escape via before the sensor nets can wall them in
    r.prefix("/PYRO1", [(585, 234), (572, 234)], end_via=True)
    r.prefix("/PYRO2", [(585, 247), (572, 247)], end_via=True)
    r.refreeze()
    # phase 1: fine-pitch parts first (IMU, baro, USB); their routes are then frozen
    fine = {"U2", "U3", "J9"}
    import random
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    rnd = random.Random(seed)
    first = [n for n in nets if any(pd["ref"] in fine for pd in r.pads[n])]
    if seed:
        rnd.shuffle(first)
    first = [n for n in first if n not in HAND]     # filtered after the shuffle so seeds order the other nets as before
    t0 = time.time()
    # every ground / 3V3 pad gets its plane via first, and those stubs are permanent
    r.route_gnd("GND", 0.4, False)
    r.route_gnd("+3V3", 0.4, False)
    print("plane stubs: fails %s" % r.fail); sys.stdout.flush()
    for rec in r.recs:
        rec["fixed"] = True
    r.refreeze()
    q1 = list(first); c1 = {}
    while q1:
        n = q1.pop(0); c1[n] = c1.get(n, 0) + 1
        r.fail = [f for f in r.fail if f[0] != n]
        if any(rec["net"] == n for rec in r.recs):
            r.recs = [rec for rec in r.recs if rec["net"] != n or rec.get("fixed")]; r.rebuild()
        for m in r.route_net(n, width(n), c1[n] <= 10):
            if m in PLANES:
                r.route_gnd(m, 0.4, False, only=fine)
            elif m not in q1:
                q1.append(m)
    print("phase 1: %d nets, fails %s, %.0fs" % (len(first), r.fail, time.time() - t0)); sys.stdout.flush()
    for rec in r.recs:
        rec["fixed"] = True
    r.refreeze()
    nets = [n for n in nets if n not in first]
    k = sum(1 for n in nets if width(n) == 0.6)
    rest = nets[k:]
    if seed:
        rest = sorted(rest, key=lambda n: hpwl(n) * rnd.uniform(0.6, 1.6))
    queue = [n for n in nets[:k] + rest if n not in HAND]
    for rec in r.recs:
        rec["perm"] = True          # escapes, plane stubs and fine-pitch nets are never touched again

    def run(queue, lock_now=(), budget=500):
        count = {}; steps = 0; ripcount = {n: 3 for n in lock_now}
        while queue and steps < budget:
            n = queue.pop(0); steps += 1
            count[n] = count.get(n, 0) + 1
            r.fail = [f for f in r.fail if f[0] != n or f[0] in first]
            if any(rec["net"] == n and not rec.get("perm") for rec in r.recs):
                r.recs = [rec for rec in r.recs if rec["net"] != n or rec.get("perm")]
                r.refreeze()
            ripped = r.route_net(n, width(n), count[n] <= 12)
            for m in ripped:
                ripcount[m] = ripcount.get(m, 0) + 1
                if m not in queue:
                    queue.append(m)
            if ripcount.get(n, 0) >= 3 and not any(f[0] == n for f in r.fail):
                for rec in r.recs:
                    if rec["net"] == n:
                        rec["fixed"] = True
                r.refreeze()
        return steps

    steps = run(queue)
    for rnd_i in range(8):
        bad = sorted(set(f[0] for f in r.fail if f[0] not in first))
        if not bad:
            break
        print("repair round %d: %s  (%.0fs)" % (rnd_i, bad, time.time() - t0)); sys.stdout.flush()
        for rec in r.recs:           # unlock everything that is not permanent, then route the failed nets first and lock them
            if not rec.get("perm"):
                rec["fixed"] = False
        r.refreeze()
        steps += run(list(bad), lock_now=bad, budget=250)
    r.emit()
    full = [(0.0, 0.0), (L, 0.0), (L, W), (0.0, W)]
    add_zone(board, "GND", pcbnew.In1_Cu, full, 0, "GND plane L2", 0.2, thermal=False)
    add_zone(board, "+3V3", pcbnew.In2_Cu, full, 0, "3V3 plane L3", 0.2, thermal=False)
    add_zone(board, "GND", pcbnew.F_Cu, full, 0, "GND pour top", 0.25)
    add_zone(board, "GND", pcbnew.B_Cu, full, 0, "GND pour bottom", 0.25)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(os.path.join(PROJ, "tvc_fc_routed%s.kicad_pcb" % ("_%d" % seed if seed else "")), board)
    print("seed %d" % seed)
    print("done %.0fs steps %d rips %d tracks %d vias %d FAILED %d" % (time.time() - t0, steps, r.rips, len(r.tracks), len(r.vias), len(r.fail)))
    for f in r.fail:
        print("  FAIL", f)


def stage_finish():
    board = pcbnew.LoadBoard(os.path.join(PROJ, "tvc_fc_routed.kicad_pcb"))
    S = pcbnew.F_SilkS
    for fp in board.GetFootprints():      # buzzer dummy pad sat on D2: nudge the buzzer 0.7 mm (its tracks still land inside its 2.4 mm pads)
        if fp.GetReference() == "BZ1":
            fp.SetPosition(P(place.PL["BZ1"][0] + 0.3, place.PL["BZ1"][1]))
            for pad in fp.Pads():
                if pad.GetNumber() == "":   # the two dummy (mechanical) pads can be a little smaller than the datasheet 2.3 mm
                    pad.SetSize(pcbnew.F_Cu, VECTOR2I(FromMM(2.0), FromMM(2.0)))
    text(board, "TVC-FC v2.0", 46.0, 6.4 + 30.4, 1.2, S, 0, 0.2) if False else None
    text(board, "TVC-FC v2.3", 6.6, 28.6, 0.9, S, 0, 0.15)
    for i, ref in enumerate(["J4", "J5", "J6", "J7"]):
        x, y, _ = place.PL[ref]
        text(board, "S%d" % (i + 1), 11.9, y - 1.3, 0.8, S, 0, 0.13)
    for fp in board.GetFootprints():
        if fp.GetReference() in ("J8", "J3", "J2", "J4", "J5", "J6", "J7", "C8", "D4", "D5", "SW1", "SW2", "Q4", "Q5", "J9", "U7", "U3"):
            fp.Reference().SetVisible(False)
    text(board, "G  +  S", 4.8, 10.2, 0.8, S, 0, 0.13)
    text(board, "2- 2+ 1- 1+", 13.4, 8.3, 0.8, S, 0, 0.13)
    text(board, "PYRO", 4.2, 8.3, 0.8, S, 0, 0.13)
    text(board, "ARM", 23.0, 4.9, 0.8, S, 0, 0.13)
    text(board, "EXT SW", 29.5, 4.9, 0.8, S, 0, 0.13)
    text(board, "PWR", 37.0, 5.6, 0.8, S, 0, 0.13)
    text(board, "STAT", 43.2, 5.0, 0.7, S, 0, 0.12)
    text(board, "ARMED", 22.6, 7.0, 0.7, S, 0, 0.12) if False else None
    text(board, "RST", 67.0, 5.0, 0.7, S, 0, 0.12) if False else None
    text(board, "BAT  -   +", 12.6, 37.2, 0.8, S, 0, 0.13)
    text(board, "BOOT", 58.0, 37.3, 0.7, S, 0, 0.12)
    text(board, "EXP 3V3 I2C", 66.0, 30.6, 0.7, S, 0, 0.12) if False else None
    for ref, lab in (("TP1", "3V3"), ("TP2", "5V"), ("TP3", "BAT"), ("TP4", "GND"), ("TP5", "TX"), ("TP6", "RX")):
        x, y, _ = place.PL[ref]
        text(board, lab, x, y + 1.7, 0.7, S, 0, 0.12)
    text(board, "TVC-FC v2.3 / 4-layer: L1 sig, L2 GND, L3 3V3, L4 sig", 32.0, 19.0, 1.0, pcbnew.B_SilkS, 0, 0.15)
    # wide copper for the 5 V servo rail on both outer layers
    for lay in (pcbnew.F_Cu,):
        add_zone(board, "+5V", lay, [(9.4, 9.2), (21.6, 9.2), (21.6, 17.6), (19.6, 17.6), (18.4, 18.9), (15.9, 18.9), (15.9, 25.1), (15.0, 26.6), (9.4, 26.6)], 2, "5V servo rail", 0.25, thermal=False)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    write_project()   # SaveBoard can reset the rules file to KiCad defaults
    print("finished board saved")


def stage_check():
    board = pcbnew.LoadBoard(PCB)
    items = []
    for fp in board.GetFootprints():
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False, False)
        m = lambda v, o: round(pcbnew.ToMM(v) - o, 2)
        r = [m(bb.GetLeft(), OX), m(bb.GetTop(), OY), m(bb.GetRight(), OX), m(bb.GetBottom(), OY)]
        if fp.GetReference() == "U1":
            r = [place.XM - 13.5, place.YM - 9.75, L, place.YM + 9.75]
        items.append((fp.GetReference(), r))
    n = 0
    for i, (a, ra) in enumerate(items):
        if a not in ("J9", "SW1", "U1") and (ra[0] < 0.2 or ra[1] < 0.2 or ra[2] > L - 0.2 or ra[3] > W - 0.2):
            print("EDGE", a, ra); n += 1
        for b, rb in items[i + 1:]:
            ox = min(ra[2], rb[2]) - max(ra[0], rb[0]); oy = min(ra[3], rb[3]) - max(ra[1], rb[1])
            if ox > 0.01 and oy > 0.01:
                print("OVERLAP %s %s  dx=%.2f dy=%.2f   %s %s" % (a, b, ox, oy, ra, rb)); n += 1
    print("placement problems:", n)


if __name__ == "__main__":
    {"place": stage_place, "check": stage_check, "route_in": stage_route_in, "route": stage_route, "finish": stage_finish}[sys.argv[1]]()

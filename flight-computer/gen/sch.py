"""Generate tvc_fc.kicad_sch from design.py as wired sub-circuits.

Parts are placed by hand per block (schlayout.py); wires are found by a small grid router.
Every net still carries its name as a label, so net names match the board.
Checked by: kicad-cli ERC + check_net.py (netlist must equal design.py)."""
import os, uuid, heapq, math
import symlib, design
from sexpr import dumps
import schlayout as LY

PROJ = r"D:\Claude\TVCRocket\kicad\tvc_fc"
symlib.EXTRA["tvc_fc"] = os.path.join(PROJ, "tvc_fc.kicad_sym")
ROOT = "6f0c2a54-7b1e-4c7e-9d0a-000000000001"
NS = uuid.UUID("12345678-1234-5678-1234-567812345678")
G = 1.27                       # grid cell, mm. Layout unit u = 2 cells.
FONT = "(effects (font (size 1.27 1.27))"
CW = 1.05                      # approx char width, mm
SYMNETS = {"GND": "power:GND", "+3V3": "power:+3V3", "+5V": "power:+5V", "VBUS": "power:VBUS"}
DIRV = {"R": (1, 0), "L": (-1, 0), "U": (0, -1), "D": (0, 1)}
ANG = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}

out, libsyms = [], {}
occ, blocked, hv, nodes, nocross, attach = {}, set(), {}, set(), set(), {}
textres = set()
pwr_n = [0]
warn = []


def uid(*k):
    return str(uuid.uuid5(NS, "/".join(str(x) for x in k)))


def mm(c):
    return round(c * G, 4)


def lib(lib_id):
    if lib_id not in libsyms:
        libsyms[lib_id] = symlib.get(lib_id)
    return libsyms[lib_id]


def tf(px, py, rot, mir):
    """lib offset (y up, mm) -> sheet offset in cells (y down)."""
    x, y = px, -py
    for _ in range(rot // 90):
        x, y = y, -x
    if mir:
        x = -x
    return int(round(x / G)), int(round(y / G))


def text_cells(cx_mm, cy_mm, s):
    w = len(s) * CW
    for k in range(int((cx_mm - w / 2) / G), int((cx_mm + w / 2) / G) + 2):
        textres.add((k, int(round(cy_mm / G))))
        textres.add((k, int(round(cy_mm / G)) - 1))


def emit_symbol(lib_id, ref, value, c, rot, mir, fp, props, pinnums, refpos, valpos, hide_val=False):
    lib(lib_id)
    x, y = mm(c[0]), mm(c[1])
    fa = 90 if rot in (90, 270) else 0
    t = ['(symbol (lib_id "%s") (at %s %s %d)%s (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp no) (uuid "%s")' % (
        lib_id, x, y, rot, " (mirror y)" if mir else "", "no" if ref.startswith("#") else "yes", uid("sym", ref))]
    t.append('(property "Reference" "%s" (at %s %s %d) %s%s))' % (ref, round(refpos[0], 3), round(refpos[1], 3), fa, FONT, " (hide yes)" if ref.startswith("#") else ""))
    t.append('(property "Value" "%s" (at %s %s %d) %s%s))' % (value, round(valpos[0], 3), round(valpos[1], 3), fa, FONT, " (hide yes)" if hide_val else ""))
    t.append('(property "Footprint" "%s" (at %s %s 0) %s (hide yes)))' % (fp, x, y, FONT))
    t.append('(property "Datasheet" "" (at %s %s 0) %s (hide yes)))' % (x, y, FONT))
    for k, v in (props or {}).items():
        t.append('(property "%s" "%s" (at %s %s 0) %s (hide yes)))' % (k, v, x, y, FONT))
    for n in pinnums:
        t.append('(pin "%s" (uuid "%s"))' % (n, uid("pin", ref, n)))
    t.append('(instances (project "tvc_fc" (path "/%s" (reference "%s") (unit 1)))))' % (ROOT, ref))
    out.append("\n".join(t))


def emit_wire(a, b):
    out.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))' % (mm(a[0]), mm(a[1]), mm(b[0]), mm(b[1]), uid("w", a, b)))


def emit_label(net, p, d, key):
    ang = ANG[d]
    just = "left" if ang in (0, 90) else "right"
    if net in design.POWER_NETS:
        out.append('(global_label "%s" (shape passive) (at %s %s %d) %s (justify %s)) (uuid "%s"))' % (net, mm(p[0]), mm(p[1]), ang, FONT, just, uid("gl", key)))
    else:
        out.append('(label "%s" (at %s %s %d) %s (justify %s bottom)) (uuid "%s"))' % (net, mm(p[0]), mm(p[1]), ang, FONT, just, uid("l", key)))


def reserve(p, d, n, also_side=False):
    for k in range(1, n + 1):
        q = (p[0] + d[0] * k, p[1] + d[1] * k)
        if q not in occ:
            blocked.add(q)
        if also_side:
            for s in (-1, 1):
                q2 = (q[0] + d[1] * s, q[1] + d[0] * s)
                if q2 not in occ:
                    blocked.add(q2)


def label_len(net):
    return int(math.ceil((len(net) * CW + (3 if net in design.POWER_NETS else 0.5)) / G)) + 1


def emit_power(net, p, d):
    """Power symbol at p with its graphic pointing in direction d."""
    pwr_n[0] += 1
    if net == "GND":
        rot = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[d]
    else:
        rot = {(0, -1): 0, (1, 0): 270, (0, 1): 180, (-1, 0): 90}[d]
    off = 3.9 if d[0] == 0 else 3.3 + len(net) * CW / 2
    vp = (mm(p[0]) + d[0] * off, mm(p[1]) + d[1] * off)
    emit_symbol(SYMNETS[net], "#PWR%03d" % pwr_n[0], net, p, rot, False, "", None, ["1"], (mm(p[0]), mm(p[1])), vp, hide_val=(net == "GND" and d[0] != 0))
    reserve(p, d, 3 if d[0] == 0 else 2 + int(len(net) * CW / G) + 2, also_side=True)


def claim(p, net):
    assert occ.get(p, net) == net, "point %s wanted by %s is already %s" % (p, net, occ[p])
    occ[p] = net


def stub(net, p, d, n):
    """Straight wire of n cells from p; returns the end point."""
    q = p
    for _ in range(n):
        q2 = (q[0] + d[0], q[1] + d[1])
        if occ.get(q2, net) != net or q2 in blocked:
            warn.append("stub for %s at %s blocked" % (net, p))
        claim(q2, net)
        q = q2
    if n:
        emit_wire(p, q)
        nodes.add(q)
    return q


# ---------------------------------------------------------------- router
def route(net, tree, target, box, own=()):
    pq, best, prev, cnt = [], {}, {}, 0
    for s in tree:
        if s in nocross:
            continue
        st = (s, None, False)
        best[st] = 0
        heapq.heappush(pq, (0, cnt, st)); cnt += 1
    while pq:
        c, _, st = heapq.heappop(pq)
        if best.get(st, 1e9) < c:
            continue
        p, dr, must = st
        if p == target:
            path = [p]
            while st in prev:
                st = prev[st]
                path.append(st[0])
            return path[::-1]
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if must and d != dr:
                continue
            if dr is not None and d == (-dr[0], -dr[1]):
                continue
            q = (p[0] + d[0], p[1] + d[1])
            if not (box[0] <= q[0] <= box[2] and box[1] <= q[1] <= box[3]):
                continue
            nm = False
            if q == target:
                step = 1
            elif q in blocked:
                continue
            else:
                o = occ.get(q)
                if o is None:
                    step = 1
                    for s in (-1, 1):
                        n2 = (q[0] + d[1] * s, q[1] + d[0] * s)
                        if occ.get(n2) not in (None, net):
                            step += 2
                elif o == net:
                    if q not in own:
                        continue
                    step = 1
                else:
                    perp = "v" if d[1] == 0 else "h"
                    if q in nodes or q in nocross or hv.get(q) != {perp}:
                        continue
                    step, nm = 12, True
            if dr is not None and d != dr:
                step += 4
            ns = (q, d, nm)
            nc = c + step
            if nc < best.get(ns, 1e9):
                best[ns] = nc
                prev[ns] = st
                heapq.heappush(pq, (nc, cnt, ns)); cnt += 1
    return None


def add_path(net, path, tree, edges):
    for a, b in zip(path, path[1:]):
        edges.add((min(a, b), max(a, b)))
        dn = "h" if a[1] == b[1] else "v"
        for pt in (a, b):
            if occ.get(pt, net) == net:
                occ[pt] = net
                hv.setdefault(pt, set()).add(dn)
                tree.add(pt)
            else:
                nocross.add(pt)
    nodes.add(path[0]); nodes.add(path[-1])
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            nodes.add(b)


def emit_tree(net, edges, key):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    isnode = lambda p: len(adj[p]) != 2 or (p in nodes and occ.get(p) == net) or p in attach
    wires = []
    for p in adj:
        if not isnode(p):
            continue
        for q in adj[p]:
            a, b = p, q
            while not isnode(b):
                n = [x for x in adj[b] if x != a][0]
                a, b = b, n
            if p < b:
                wires.append((p, b))
                emit_wire(p, b)
        if len(adj[p]) + attach.get(p, 0) >= 3:
            out.append('(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid "%s"))' % (mm(p[0]), mm(p[1]), uid("j", key, p)))
    return wires


def auto_label(net, wires, first, key):
    n = label_len(net)
    cands = []
    for a, b in sorted(wires, key=lambda w: (w[0][1] != w[1][1], -(abs(w[1][0] - w[0][0]) + abs(w[1][1] - w[0][1])))):
        if a[1] == b[1]:
            cands += [(x, a[1]) for x in range(min(a[0], b[0]), max(a[0], b[0]) + 1)]
        else:
            cands += [(a[0], y) for y in range(min(a[1], b[1]), max(a[1], b[1]) + 1)]
    for sgn in (1, -1):
        for ax, ay in cands + [first]:
            cells = [(ax + sgn * k, ay - 1) for k in range(n)]
            if all(c not in occ and c not in blocked and c not in textres for c in cells):
                for c in cells:
                    textres.add(c); blocked.add(c)
                emit_label(net, (ax, ay), (sgn, 0), key)
                return
    warn.append("no clean label spot for %s (%s)" % (net, key))
    emit_label(net, first, (1, 0), key)


# ---------------------------------------------------------------- build
def build():
    parts = {p["ref"]: p for p in design.P}
    netblocks = {}
    placed = {}
    groups = {}            # key -> dict(net, pts=[], term=bool, block)
    rects = []
    for bname, blk in LY.BLOCKS.items():
        ox, oy = blk["at"][0] * 2, (blk["at"][1] + 2) * 2
        box = (blk["at"][0] * 2 + 1, blk["at"][1] * 2 + 1, (blk["at"][0] + blk["size"][0]) * 2 - 1, (blk["at"][1] + blk["size"][1]) * 2 - 1)
        blk["box"], blk["o"] = box, (ox, oy)
        rects.append((bname, blk))
        for ref, spec in blk["parts"].items():
            x, y = spec[0], spec[1]
            rot = spec[2] if len(spec) > 2 else 0
            opt = spec[3] if len(spec) > 3 else ""
            placed[ref] = (bname, (ox + int(round(x * 2)), oy + int(round(y * 2))), rot, "m" in opt, opt)
    missing = [r for r in parts if r not in placed]
    assert not missing, "not placed: %s" % missing
    # ---- symbols, pins, bodies
    pinpts = {}
    for ref, (bname, c, rot, mir, opt) in placed.items():
        part = parts[ref]
        pl = symlib.pins(lib(part["lib"]))
        pts = []
        for p in pl:
            dx, dy = tf(p["x"], p["y"], rot, mir)
            a = math.radians(p["angle"])
            ox_, oy_ = tf(-math.cos(a) * G, -math.sin(a) * G, rot, mir)
            pts.append((p, (c[0] + dx, c[1] + dy), (ox_, oy_)))
        xs = [q[0] for _, q, _ in pts] or [c[0]]; ys = [q[1] for _, q, _ in pts] or [c[1]]
        e = 1 if len(pl) <= 2 else 2
        outs = {d for _, _, d in pts}
        x0 = min(xs) - (0 if (-1, 0) in outs else e); x1 = max(xs) + (0 if (1, 0) in outs else e)
        y0 = min(ys) - (0 if (0, -1) in outs else e); y1 = max(ys) + (0 if (0, 1) in outs else e)
        if len(pl) == 1:
            d = pts[0][2]
            x0, x1, y0, y1 = c[0] - 1, c[0] + 1, c[1] - (3 if d == (0, 1) else 0), c[1] + (3 if d == (0, -1) else 0)
        ppts = {q for _, q, _ in pts}
        if len(pl) == 2 and xs[0] == xs[1]:
            y0, y1 = min(ys) + 1, max(ys) - 1
        elif len(pl) == 2 and ys[0] == ys[1]:
            x0, x1 = min(xs) + 1, max(xs) - 1
        for bx in range(x0, x1 + 1):
            for by in range(y0, y1 + 1):
                if (bx, by) not in ppts:
                    blocked.add((bx, by))
        # field positions (centre-justified)
        X, Y = mm(c[0]), mm(c[1])
        rw, vw = len(ref) * CW, len(part["value"]) * CW
        two = len(pl) == 2
        vert = two and xs[0] == xs[1]
        if two and vert:
            rp, vp = (X + 1.7 + rw / 2, Y - 1.1), (X + 1.7 + vw / 2, Y + 1.2)
        elif two:
            s = 1 if "b" in opt else -1
            rp, vp = (X, Y + (2.3 if s > 0 else -3.7)), (X, Y + (3.9 if s > 0 else -2.1))
        elif len(pl) == 1:
            rp, vp = (X + 1.6 + rw / 2, Y - 3.4), (X + 1.6 + vw / 2, Y - 1.8)
        elif part["lib"].startswith("Transistor_FET") and rot == 0:
            rp, vp = (X + 4.2 + rw / 2, Y - 1.2), (X + 4.2 + vw / 2, Y + 1.2)
        elif part["lib"].startswith("Transistor_FET"):
            rp, vp = (X, Y - 8.2), (X, Y - 6.5)
        else:
            rp, vp = (mm(x0) + rw / 2, mm(y0) - 3.0), (mm(x0) + vw / 2, mm(y0) - 1.3)
        text_cells(rp[0], rp[1], ref); text_cells(vp[0], vp[1], part["value"])
        props = {"LCSC Part #": part["lcsc"].lstrip("*")} if part["lcsc"] else {}
        if part["lcsc"].startswith("*"):
            props["LCSC verified"] = "no - check on jlcpcb.com/parts"
        emit_symbol(part["lib"], ref, part["value"], c, rot, mir, part["fp"], props, [p["number"] for p in pl], rp, vp)
        seen = {}
        for p, q, d in pts:
            net = part["pins"].get(p["number"])
            if q in seen:
                assert seen[q] == net, "stacked pins differ on %s" % ref
                continue
            seen[q] = net
            if net is None:
                out.append('(no_connect (at %s %s) (uuid "%s"))' % (mm(q[0]), mm(q[1]), uid("nc", ref, p["number"])))
                occ[q] = "#nc%s.%s" % (ref, p["number"])
                continue
            claim(q, net)
            nodes.add(q)
            attach[q] = attach.get(q, 0) + 1
            pinpts[(ref, p["number"])] = (net, q, d, bname)
            netblocks.setdefault(net, set()).add(bname)
    # ---- terminals
    member_of = {}
    for bname, blk in LY.BLOCKS.items():
        ox, oy = blk["o"]
        for i, t in enumerate(blk.get("terms", [])):
            net, x, y, dr = t[0], t[1], t[2], t[3]
            members = t[4] if len(t) > 4 else None
            p = (ox + int(round(x * 2)), oy + int(round(y * 2)))
            key = (bname, net, i if members is not None else "default")
            g = groups.setdefault(key, dict(net=net, pts=[], term=True, block=bname))
            g["term"] = True
            g["pts"].insert(0, p)
            claim(p, net); nodes.add(p); attach[p] = attach.get(p, 0) + 1
            if net in SYMNETS:
                emit_power(net, p, DIRV[dr])
            else:
                emit_label(net, p, DIRV[dr], key)
                reserve(p, DIRV[dr], label_len(net), also_side=True)
            for m in (members or []):
                member_of[(bname, net, m)] = key
    # ---- assign pins to groups / stubs
    singles = []
    for (ref, num), (net, q, d, bname) in pinpts.items():
        key = member_of.get((bname, net, ref))
        if key is None:
            if net in SYMNETS or net in LY.BLOCKS[bname].get("nowire", ()):
                singles.append((net, q, d, ref, num))
                continue
            key = (bname, net, "default")
        g = groups.setdefault(key, dict(net=net, pts=[], term=False, block=bname))
        if q not in g["pts"]:
            g["pts"].append(q)
    for key, g in list(groups.items()):
        if len(g["pts"]) == 1 and not g["term"] and attach.get(g["pts"][0], 0) < 2:
            net, q = g["net"], g["pts"][0]
            ref, num = next(k for k, v in pinpts.items() if v[1] == q and v[0] == net)
            singles.append((net, q, pinpts[(ref, num)][2], ref, num))
            del groups[key]
    done = set()
    for net, q, d, ref, num in singles:
        if q in done:
            continue
        done.add(q)
        if net in SYMNETS:
            e = stub(net, q, d, 0 if d[0] == 0 else 2)
            emit_power(net, e, d)
        else:
            e = stub(net, q, d, 2)
            emit_label(net, e, d, (ref, num))
            reserve(e, d, label_len(net), also_side=True)
    # ---- route groups, small ones first
    def span(g):
        xs = [p[0] for p in g["pts"]]; ys = [p[1] for p in g["pts"]]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))
    for key, g in sorted(groups.items(), key=lambda kv: span(kv[1])):
        net, pts = g["net"], g["pts"]
        box = LY.BLOCKS[g["block"]]["box"]
        tree, edges = {pts[0]}, set()
        todo = pts[1:]
        while todo:
            todo.sort(key=lambda p: min(abs(p[0] - t[0]) + abs(p[1] - t[1]) for t in tree))
            p = todo.pop(0)
            if p in tree:
                continue
            path = route(net, tree, p, box, set(pts))
            if path is None:
                warn.append("UNROUTED %s to %s in %s" % (net, p, key[0]))
                continue
            add_path(net, path, tree, edges)
        g["edges"] = edges
    for key, g in groups.items():
        wires = emit_tree(g["net"], g["edges"], key)
        if not g["term"]:
            auto_label(g["net"], wires, g["pts"][0], key)
    # ---- frames, titles, notes
    for bname, blk in rects:
        x0, y0 = blk["at"][0] * 2.54, blk["at"][1] * 2.54
        x1, y1 = x0 + blk["size"][0] * 2.54, y0 + blk["size"][1] * 2.54
        out.append('(rectangle (start %s %s) (end %s %s) (stroke (width 0.25) (type dash)) (fill (type none)) (uuid "%s"))' % (x0, y0, x1, y1, uid("rect", bname)))
        out.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size 2.2 2.2) (thickness 0.4) (bold yes)) (justify left bottom)) (uuid "%s"))' % (
            bname, x0 + 2, y0 + 4.5, uid("title", bname)))
        for i, (tx, ty, s) in enumerate(blk.get("notes", [])):
            out.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size 1.3 1.3)) (justify left bottom)) (uuid "%s"))' % (
                s, x0 + tx * 2.54, y0 + (ty + 2) * 2.54, uid("note", bname, i)))
    # ---- power flags
    fx, fy = LY.FLAGS_AT[0] * 2, LY.FLAGS_AT[1] * 2
    for i, net in enumerate(design.FLAG_NETS):
        p = (fx + i * 16, fy)
        emit_symbol("power:PWR_FLAG", "#FLG%02d" % (i + 1), "PWR_FLAG", p, 0, False, "", None, ["1"], (mm(p[0]), mm(p[1])), (mm(p[0]), mm(p[1]) - 5))
        e = stub(net, p, (0, 1), 2)
        if net in SYMNETS:
            emit_power(net, e, (0, 1) if net == "GND" else (0, 1))
        else:
            emit_label(net, e, (0, 1), ("flag", net))
    out.append('(text "Power flags (tell ERC these nets are driven)" (exclude_from_sim no) (at %s %s 0) (effects (font (size 1.5 1.5)) (justify left bottom)) (uuid "%s"))' % (
        mm(fx) - 5, mm(fy) - 9, uid("flagnote")))
    head = ['(kicad_sch (version 20250610) (generator "eeschema") (generator_version "9.99")', '(uuid "%s")' % ROOT, '(paper "%s")' % LY.PAPER,
            '(title_block (title "TVC Flight Computer") (date "2026-11-15") (rev "2.1") (company "TVC Rocket project")',
            ' (comment 1 "ESP32-S3 + BMI088 + BMP390, 4 servo, 2 pyro, 2S LiPo") (comment 2 "Generated from gen/design.py + gen/schlayout.py"))']
    ls = "(lib_symbols\n" + "\n".join(dumps(libsyms[k]) for k in sorted(libsyms)) + "\n)"
    tail = '(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)'
    open(os.path.join(PROJ, "tvc_fc.kicad_sch"), "w", encoding="utf-8").write("\n".join(head) + "\n" + ls + "\n" + "\n".join(out) + "\n" + tail + "\n")
    print("schematic written: %d parts, %d wired groups, %d warnings" % (len(design.P), len(groups), len(warn)))
    for w in warn:
        print("  WARN", w)


if __name__ == "__main__":
    build()

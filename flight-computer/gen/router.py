"""Small grid maze router with rip-up-and-reroute for the TVC flight computer (runs inside KiCad's python).
Two routing layers (F.Cu, B.Cu); inner layers are solid GND planes reached through vias.
Grid 0.1 mm. Obstacles are rasterised per track-width tier, inflated by half width + clearance."""
import heapq, math
import numpy as np
import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I

G = 0.1
CL = 0.15            # copper clearance used everywhere
MARGIN = 0.02
TIERS = [0.2, 0.4, 0.6]
VIA_D, VIA_H = 0.5, 0.25
EDGE = 0.3
VIA_COST = 30.0
B_COST = 1.15        # mild preference for the top layer
SOFT = 30.0          # cost per cell of pushing through another net's track (it gets ripped up)
FREE, BLOCK = -1, -2
MOVES = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]


class Router:
    def __init__(self, board, ox, oy, L, W):
        self.b, self.ox, self.oy, self.L, self.W = board, ox, oy, L, W
        self.nx, self.ny = int(round(L / G)) + 1, int(round(W / G)) + 1
        self.own = [[np.full((self.ny, self.nx), FREE, np.int32) for _ in range(2)] for _ in TIERS]
        self.novia = np.zeros((self.ny, self.nx), bool)
        self.netid = {}
        self.fail = []
        self.recs = []     # committed routes: dict(net, path, w, end_via)
        self.rips = 0
        self.tracks, self.vias = [], []

    # ---------- map helpers ----------
    def nid(self, name):
        return self.netid.setdefault(name, len(self.netid) + 1)

    def rect_cells(self, x0, y0, x1, y1):
        ix0 = max(0, int(math.ceil(x0 / G - 1e-6))); ix1 = min(self.nx - 1, int(math.floor(x1 / G + 1e-6)))
        iy0 = max(0, int(math.ceil(y0 / G - 1e-6))); iy1 = min(self.ny - 1, int(math.floor(y1 / G + 1e-6)))
        return ix0, iy0, ix1, iy1

    def block(self, layers, x0, y0, x1, y1, net, extra=0.0):
        for k, w in enumerate(TIERS):
            d = w / 2 + CL + MARGIN + extra
            ix0, iy0, ix1, iy1 = self.rect_cells(x0 - d, y0 - d, x1 + d, y1 + d)
            if ix1 < ix0 or iy1 < iy0:
                continue
            for l in layers:
                sub = self.own[k][l][iy0:iy1 + 1, ix0:ix1 + 1]
                if net == BLOCK:
                    sub[:] = BLOCK
                else:
                    sub[(sub != FREE) & (sub != net)] = BLOCK
                    sub[sub == FREE] = net

    def no_via(self, x0, y0, x1, y1, d):
        ix0, iy0, ix1, iy1 = self.rect_cells(x0 - d, y0 - d, x1 + d, y1 + d)
        if ix1 >= ix0 and iy1 >= iy0:
            self.novia[iy0:iy1 + 1, ix0:ix1 + 1] = True

    # ---------- load board geometry ----------
    def load(self, under_module=None):
        mm = lambda v, o: ToMM(v) - o
        self.pads = {}
        for fp in self.b.GetFootprints():
            for pad in fp.Pads():
                bb = pad.GetBoundingBox()
                r = (mm(bb.GetLeft(), self.ox), mm(bb.GetTop(), self.oy), mm(bb.GetRight(), self.ox), mm(bb.GetBottom(), self.oy))
                att = pad.GetAttribute()
                net = pad.GetNetname()
                layers = [0] if att == pcbnew.PAD_ATTRIB_SMD else [0, 1]
                n = self.nid(net) if net else BLOCK
                self.block(layers, r[0], r[1], r[2], r[3], n, 0.1 if (n == BLOCK and att != pcbnew.PAD_ATTRIB_SMD) else 0.0)
                self.no_via(r[0], r[1], r[2], r[3], VIA_D / 2 + (0.08 if att == pcbnew.PAD_ATTRIB_SMD else CL + 0.2))
                if net:
                    self.pads.setdefault(net, []).append(dict(ref=fp.GetReference(), num=pad.GetNumber(), layers=layers, rect=r,
                                                               dim=min(r[2] - r[0], r[3] - r[1]), c=((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)))
        zones = list(self.b.Zones())
        for fp in self.b.GetFootprints():
            zones += list(fp.Zones())
        for z in zones:
            if not z.GetIsRuleArea():
                continue
            bb = z.GetBoundingBox()
            r = (mm(bb.GetLeft(), self.ox), mm(bb.GetTop(), self.oy), mm(bb.GetRight(), self.ox), mm(bb.GetBottom(), self.oy))
            ls = [l for l, kl in ((0, pcbnew.F_Cu), (1, pcbnew.B_Cu)) if z.GetLayerSet().Contains(kl)]
            if z.GetDoNotAllowTracks() and ls:
                for k, w in enumerate(TIERS):
                    ix0, iy0, ix1, iy1 = self.rect_cells(r[0] - w / 2, r[1] - w / 2, r[2] + w / 2, r[3] + w / 2)
                    if ix1 >= ix0 and iy1 >= iy0:
                        for l in ls:
                            self.own[k][l][iy0:iy1 + 1, ix0:ix1 + 1] = BLOCK
            if z.GetDoNotAllowVias():
                self.no_via(r[0], r[1], r[2], r[3], VIA_D / 2)
        if under_module:
            x0, y0, x1, y1 = under_module
            ix0, iy0, ix1, iy1 = self.rect_cells(x0, y0, x1, y1)
            for k in range(len(TIERS)):
                self.own[k][0][iy0:iy1 + 1, ix0:ix1 + 1] = BLOCK
            self.no_via(x0, y0, x1, y1, 0.3)
        for k, w in enumerate(TIERS):
            d = int(math.ceil((EDGE + w / 2 + 0.02) / G))
            for l in range(2):
                a = self.own[k][l]
                a[:d + 1, :] = BLOCK; a[-d - 1:, :] = BLOCK; a[:, :d + 1] = BLOCK; a[:, -d - 1:] = BLOCK
        dv = int(math.ceil((EDGE + VIA_D / 2 + 0.05) / G))
        self.novia[:dv + 1, :] = True; self.novia[-dv - 1:, :] = True; self.novia[:, :dv + 1] = True; self.novia[:, -dv - 1:] = True
        self.base = [[a.copy() for a in t] for t in self.own]
        self.base_novia = self.novia.copy()
        self.base0 = [[a.copy() for a in t] for t in self.own]
        self.base0_novia = self.novia.copy()

    def refreeze(self):
        """Recompute the permanent map: pads + every route marked fixed."""
        self.own = [[a.copy() for a in t] for t in self.base0]
        self.novia = self.base0_novia.copy()
        for rec in self.recs:
            if rec.get("fixed"):
                self.apply(rec)
        self.base = [[a.copy() for a in t] for t in self.own]
        self.base_novia = self.novia.copy()
        for rec in self.recs:
            if not rec.get("fixed"):
                self.apply(rec)

    def rebuild(self):
        self.own = [[a.copy() for a in t] for t in self.base]
        self.novia = self.base_novia.copy()
        for rec in self.recs:
            if not rec.get("fixed"):
                self.apply(rec)

    def apply(self, rec):
        n = self.netid[rec["net"]]; path = rec["path"]; w = rec["w"]
        for i, c in enumerate(path):
            self.block([c[0]], c[1] * G - w / 2, c[2] * G - w / 2, c[1] * G + w / 2, c[2] * G + w / 2, n)
            if i + 1 < len(path) and path[i + 1][0] != c[0]:
                self.mark_via(n, c[1], c[2])
        if rec["end_via"]:
            self.mark_via(n, path[-1][1], path[-1][2])

    def mark_via(self, n, x, y):
        X, Y = x * G, y * G
        self.block([0, 1], X - VIA_D / 2, Y - VIA_D / 2, X + VIA_D / 2, Y + VIA_D / 2, n)
        self.no_via(X, Y, X, Y, VIA_D + 0.3)

    def commit(self, net, path, w, end_via=False):
        rec = dict(net=net, path=path, w=w, end_via=end_via)
        self.recs.append(rec)
        self.apply(rec)
        return list(path)

    def conflicts(self, net, path, w):
        """Committed routes of other nets that the new path would violate."""
        mask = [np.zeros((self.ny, self.nx), bool) for _ in range(2)]
        k = int(math.ceil((w / 2 + CL + MARGIN + 0.3) / G))
        kv = int(math.ceil((VIA_D / 2 + CL + MARGIN + 0.3) / G))
        for i, (l, x, y) in enumerate(path):
            via = (i + 1 < len(path) and path[i + 1][0] != l) or (i > 0 and path[i - 1][0] != l)
            for ll, kk in (((0, kv), (1, kv)) if via else ((l, k),)):
                mask[ll][max(0, y - kk):y + kk + 1, max(0, x - kk):x + kk + 1] = True
        out = []
        for rec in self.recs:
            if rec["net"] == net or rec.get("fixed"):
                continue
            p = rec["path"]
            hit = False
            for i, (l, x, y) in enumerate(p):
                if mask[l][y, x] or ((i + 1 < len(p) and p[i + 1][0] != l) and mask[1 - l][y, x]):
                    hit = True; break
            if not hit and rec["end_via"] and mask[1][p[-1][2], p[-1][1]]:
                hit = True
            if hit:
                out.append(rec)
        return out

    # ---------- search ----------
    def pad_cells(self, pad, l):
        if l not in pad["layers"]:
            return []
        r = pad["rect"]
        s = 0.02 if len(pad["layers"]) == 1 else 0.3 * pad["dim"]   # through-hole pads are round: stay near the middle
        ix0, iy0, ix1, iy1 = self.rect_cells(r[0] + s, r[1] + s, r[2] - s, r[3] - s)
        if ix1 < ix0:
            ix0 = ix1 = int(round(pad["c"][0] / G))
        if iy1 < iy0:
            iy0 = iy1 = int(round(pad["c"][1] / G))
        return [(l, x, y) for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1)]

    def search(self, net, tier, sources, targets, goal_via=False, max_pop=300000, soft=False):
        nx, ny = self.nx, self.ny
        n = self.netid[net]
        O = self.base if soft else self.own
        pas, hard = [], []
        for l in range(2):
            a = O[tier][l]
            pas.append(((a == FREE) | (a == n)).tobytes())
            d = self.own[tier][l]
            hard.append(((d == FREE) | (d == n)).tobytes())
        vt = len(TIERS) - 1
        nv = self.base_novia if soft else self.novia
        vok = (((O[vt][0] == FREE) | (O[vt][0] == n)) & ((O[vt][1] == FREE) | (O[vt][1] == n)) & ~nv).tobytes()
        vhard = (((self.own[vt][0] == FREE) | (self.own[vt][0] == n)) & ((self.own[vt][1] == FREE) | (self.own[vt][1] == n)) & ~self.novia).tobytes()
        tset = set(targets)
        tx = ty = 0.0
        if targets:
            tx = sum(t[1] for t in targets) / len(targets); ty = sum(t[2] for t in targets) / len(targets)
        srcset = set(sources)
        best, parent, heap = {}, {}, []
        for s in sources:
            best[s] = 0.0
            heapq.heappush(heap, (0.0 if goal_via else math.hypot(s[1] - tx, s[2] - ty), 0.0, s, None))
        pops = 0
        while heap:
            f, g, cur, par = heapq.heappop(heap)
            if g > best.get(cur, 1e18) + 1e-9:
                continue
            if cur not in parent:
                parent[cur] = par
            l, x, y = cur
            if goal_via:
                if (cur not in srcset and l == 0 and vok[y * nx + x]) or cur in tset:
                    return self.trace(parent, cur)
            elif cur in tset:
                return self.trace(parent, cur)
            pops += 1
            if pops > max_pop:
                return None
            p = pas[l]
            pd = (x - par[1], y - par[2]) if (par is not None and par[0] == l) else None
            lc = B_COST if l == 1 else 1.0
            for dx, dy, c in MOVES:
                X, Y = x + dx, y + dy
                if X < 0 or Y < 0 or X >= nx or Y >= ny:
                    continue
                nb = (l, X, Y)
                if not (p[Y * nx + X] or nb in tset or nb in srcset):
                    continue
                if dx and dy and not (p[y * nx + X] and p[Y * nx + x]):
                    continue
                ng = g + c * lc + (0.0 if pd is None or pd == (dx, dy) else 0.6)
                if soft and not hard[l][Y * nx + X]:
                    ng += SOFT
                if ng < best.get(nb, 1e18) - 1e-9:
                    best[nb] = ng
                    heapq.heappush(heap, (ng + (0.0 if goal_via else math.hypot(X - tx, Y - ty)), ng, nb, cur))
            if not goal_via and vok[y * nx + x] and pas[1 - l][y * nx + x]:
                nb = (1 - l, x, y)
                ng = g + VIA_COST + (0.0 if vhard[y * nx + x] else 4 * SOFT)
                if ng < best.get(nb, 1e18) - 1e-9:
                    best[nb] = ng
                    heapq.heappush(heap, (ng + math.hypot(x - tx, y - ty), ng, nb, cur))
        return None

    def trace(self, parent, cur):
        path = [cur]
        while parent.get(cur) is not None:
            cur = parent[cur]; path.append(cur)
        return path[::-1]

    def tier_for(self, w):
        return max(i for i, t in enumerate(TIERS) if t <= w + 1e-9)

    def try_conn(self, net, w, src, tgt, goal_via=False, allow_rip=True):
        """Route one connection; rip up blockers if needed. Returns (path, width, ripped_nets) or None."""
        for ww in ([w] if w == 0.2 else [w, 0.2]):
            path = self.search(net, self.tier_for(ww), src, tgt, goal_via=goal_via)
            if path:
                return path, ww, []
        if not allow_rip:
            return None
        path = self.search(net, 0, src, tgt, goal_via=goal_via, max_pop=500000, soft=True)
        if not path:
            return None
        bad = self.conflicts(net, path, 0.2)
        nets = sorted(set(rec["net"] for rec in bad if not rec.get("plane")))
        gnd = [rec for rec in bad if rec.get("plane")]
        # keep hand-made (fixed) pieces of a ripped net: only its auto-routed copper is torn up
        self.recs = [rec for rec in self.recs if (rec["net"] not in nets or rec.get("fixed")) and not any(rec is g for g in gnd)]
        self.rips += len(nets) + len(gnd)
        self.rebuild()
        return path, 0.2, nets + sorted(set(rec["net"] for rec in gnd))

    def route_net(self, net, width, allow_rip=True):
        """Route a whole net as a tree. Returns the nets that were ripped up on the way."""
        pads = self.pads.get(net, [])
        ripped = []
        if len(pads) < 2:
            return ripped
        order = [0]; rest = list(range(1, len(pads)))
        tree = []
        for l in pads[0]["layers"]:
            tree += self.pad_cells(pads[0], l)
        pre = [rec for rec in self.recs if rec["net"] == net and rec.get("fixed")]

        def with_stub(cells):
            """Pad cells plus any hand-made escape stub that starts on this pad (and the far side of its via)."""
            cs = set(cells); out = list(cells)
            for rec in pre:
                if rec["path"][0] in cs:
                    out += rec["path"]
                    if rec["end_via"]:
                        out.append((1, rec["path"][-1][1], rec["path"][-1][2]))
            return out
        tree = with_stub(tree)
        dist = lambda a, b: math.hypot(pads[a]["c"][0] - pads[b]["c"][0], pads[a]["c"][1] - pads[b]["c"][1])
        while rest:
            j = min(rest, key=lambda r: min(dist(r, o) for o in order))
            rest.remove(j)
            tgt = []
            for l in pads[j]["layers"]:
                tgt += self.pad_cells(pads[j], l)
            near = min(order, key=lambda o: dist(j, o))
            w = max(0.2, min(width, math.floor(min(pads[j]["dim"], pads[near]["dim"]) * 5 + 1e-6) / 5))
            w = TIERS[self.tier_for(w)]
            tgt = with_stub(tgt)
            res = self.try_conn(net, w, tree, tgt, allow_rip=allow_rip)
            if res is None:
                self.fail.append((net, pads[j]["ref"], pads[j]["num"]))
            else:
                path, ww, rp = res
                ripped += rp
                tree += self.commit(net, path, ww)
            tree += tgt
            order.append(j)
        return ripped

    def prefix(self, net, pts, w=0.2, end_via=False):
        """Commit a hand-made path given as grid waypoints [(x, y), ...] on the top layer; it is never ripped up."""
        path = [(0, pts[0][0], pts[0][1])]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            n = max(abs(x2 - x1), abs(y2 - y1))
            assert abs(x2 - x1) in (0, n) and abs(y2 - y1) in (0, n), "waypoints must be straight or 45 deg"
            sx = (x2 > x1) - (x2 < x1); sy = (y2 > y1) - (y2 < y1)
            for i in range(1, n + 1):
                path.append((0, x1 + sx * i, y1 + sy * i))
        self.nid(net)
        rec = dict(net=net, path=path, w=w, end_via=end_via, fixed=True)
        self.recs.append(rec)
        self.apply(rec)

    def protect(self):
        """Make everything routed so far permanent (never ripped up)."""
        for rec in self.recs:
            rec["fixed"] = True
        self.base = [[a.copy() for a in t] for t in self.own]
        self.base_novia = self.novia.copy()

    def route_gnd(self, net="GND", width=0.4, allow_rip=True, only=None):
        """Give every surface-mount ground pad its own short stub + via into the planes."""
        allp = self.pads.get(net, [])
        pth = [p for p in allp if 1 in p["layers"]]
        gcells = []
        for p in pth:
            gcells += self.pad_cells(p, 0)
        gset = set(gcells)
        ripped = []
        for pad in sorted(allp, key=lambda p: p["dim"]):
            if 1 in pad["layers"] or (only is not None and pad["ref"] not in only):
                continue
            a = pad["rect"]
            if any(min(a[2], q["rect"][2]) > max(a[0], q["rect"][0]) and min(a[3], q["rect"][3]) > max(a[1], q["rect"][1]) for q in pth):
                continue
            src = self.pad_cells(pad, 0)
            sset = set(src)
            if any(rec["net"] == net and rec["path"][0] in sset for rec in self.recs):
                continue
            w = TIERS[self.tier_for(max(0.2, min(width, math.floor(pad["dim"] * 5 + 1e-6) / 5)))]
            res = self.try_conn(net, w, src, gcells, goal_via=True, allow_rip=allow_rip)
            if res is None:
                self.fail.append((net, pad["ref"], pad["num"])); continue
            path, ww, rp = res
            ripped += [x for x in rp if x != net]
            self.commit(net, path, ww, end_via=path[-1] not in gset)
            self.recs[-1]["plane"] = True
        return ripped

    # ---------- write results to the board ----------
    def build_geometry(self):
        self.tracks, self.vias = [], []
        for rec in self.recs:
            net, path, w = rec["net"], rec["path"], rec["w"]
            runs = []; run = [path[0]]
            for a, b in zip(path, path[1:]):
                if a[0] != b[0]:
                    runs.append(run); run = [b]
                    self.vias.append((net, a[1] * G, a[2] * G))
                else:
                    run.append(b)
            runs.append(run)
            if rec["end_via"]:
                self.vias.append((net, path[-1][1] * G, path[-1][2] * G))
            for run in runs:
                if len(run) < 2:
                    continue
                pts = [run[0]]
                for i in range(1, len(run) - 1):
                    d1 = (run[i][1] - run[i - 1][1], run[i][2] - run[i - 1][2]); d2 = (run[i + 1][1] - run[i][1], run[i + 1][2] - run[i][2])
                    if d1 != d2:
                        pts.append(run[i])
                pts.append(run[-1])
                self.tracks.append((net, run[0][0], [(p[1] * G, p[2] * G) for p in pts], w))

    def emit(self):
        self.build_geometry()
        b = self.b
        P = lambda x, y: VECTOR2I(FromMM(self.ox + x), FromMM(self.oy + y))
        for net, l, pts, w in self.tracks:
            code = b.GetNetcodeFromNetname(net)
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2)); t.SetWidth(FromMM(w))
                t.SetLayer(pcbnew.F_Cu if l == 0 else pcbnew.B_Cu); t.SetNetCode(code); b.Add(t)
        for net, x, y in self.vias:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(P(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetWidth(pcbnew.F_Cu, FromMM(VIA_D)); v.SetDrill(FromMM(VIA_H))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNetCode(b.GetNetcodeFromNetname(net)); b.Add(v)

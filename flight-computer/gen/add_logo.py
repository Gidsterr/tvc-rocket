"""Put tvc_fc/logo_src.png (white-on-black) on B.SilkS as a filled polygon. Run with KiCad's python after
trim_flagged.py; re-running replaces the old logo (it lives in a group named "logo")."""
import os
import numpy as np, pcbnew
from PIL import Image

PROJ = r"D:\Claude\TVCRocket\kicad\tvc_fc"
PCB = os.path.join(PROJ, "tvc_fc.kicad_pcb")
CX, CY, H = 164.0, 79.0, 24.0  # absolute mm: centre under the ESP32 module, between H3/H4; logo height

a = np.array(Image.open(os.path.join(PROJ, "logo_src.png")).convert("L")) > 128
ys, xs = np.nonzero(a)
a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1][:, ::-1]  # crop; mirror so it reads right from the bottom
mm = H / a.shape[0]
x0, y0 = CX - a.shape[1] * mm / 2, CY - H / 2

ps = pcbnew.SHAPE_POLY_SET()
for r, row in enumerate(a):
    d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    for s, e in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):  # one rectangle per white run
        o = pcbnew.SHAPE_LINE_CHAIN()
        for px, py in ((s, r), (e, r), (e, r + 1), (s, r + 1)):
            o.Append(pcbnew.FromMM(float(x0 + px * mm)), pcbnew.FromMM(float(y0 + py * mm)))
        o.SetClosed(True)
        ps.AddOutline(o)
ps.Simplify()
ps.Fracture()
assert ps.OutlineCount() > 0

b = pcbnew.LoadBoard(PCB)
for g in list(b.Groups()):
    if g.GetName() == "logo":
        for it in list(g.GetItems()):
            b.Remove(it)
        b.Remove(g)
for d in b.GetDrawings():  # make room: the board label moves left of the logo (pcb.py places it here too)
    if d.GetLayer() == pcbnew.B_SilkS and d.GetClass() == "PCB_TEXT" and d.GetText().startswith("TVC-FC"):
        d.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(132.0), d.GetPosition().y))
g = pcbnew.PCB_GROUP(b); g.SetName("logo"); b.Add(g)
s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_POLY); s.SetPolyShape(ps)
s.SetFilled(True); s.SetWidth(0); s.SetLayer(pcbnew.B_SilkS); b.Add(s); g.AddItem(s)
b.Save(PCB)
bb = s.GetBoundingBox()
print("logo %.1f x %.1f mm at (%.1f, %.1f)-(%.1f, %.1f), %d outlines" % (
    bb.GetWidth() / 1e6, bb.GetHeight() / 1e6, bb.GetLeft() / 1e6, bb.GetTop() / 1e6, bb.GetRight() / 1e6, bb.GetBottom() / 1e6, ps.OutlineCount()))

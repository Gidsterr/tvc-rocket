import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else r"D:\Claude\TVCRocket\kicad\tvc_fc\tvc_fc.kicad_pcb")
import os
X0, X1, Y0, Y1 = [float(v) for v in os.environ.get("WIN", "46.5,63.5,3.0,15.0").split(",")]
mmx = lambda v: pcbnew.ToMM(v) - 100
mmy = lambda v: pcbnew.ToMM(v) - 60
inb = lambda x, y: X0 <= x <= X1 and Y0 <= y <= Y1
by = {}
for t in b.GetTracks():
    n = t.GetNetname().lstrip("/")
    if t.GetClass() == "PCB_VIA":
        x, y = mmx(t.GetX()), mmy(t.GetY())
        if inb(x, y): by.setdefault(n, []).append("via(%.2f,%.2f)" % (x, y))
    else:
        s, e = t.GetStart(), t.GetEnd()
        if inb(mmx(s.x), mmy(s.y)) or inb(mmx(e.x), mmy(e.y)):
            by.setdefault(n, []).append("%s%.1f(%.2f,%.2f>%.2f,%.2f)" % (t.GetLayerName()[0], pcbnew.ToMM(t.GetWidth()), mmx(s.x), mmy(s.y), mmx(e.x), mmy(e.y)))
for n in sorted(by): print(n, " ".join(by[n]))
print("PADS")
for f in b.GetFootprints():
    for p in f.Pads():
        x, y = mmx(p.GetPosition().x), mmy(p.GetPosition().y)
        if inb(x, y):
            bb = p.GetBoundingBox()
            print("%s.%s %s (%.2f,%.2f) %.2fx%.2f %s" % (f.GetReference(), p.GetNumber(), p.GetNetname().lstrip("/"), x, y, pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight()), "TH" if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD else ""))

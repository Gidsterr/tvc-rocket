"""Print footprint geometry (run with KiCad's python). Usage: fpinfo.py Lib:Name [...] [-p]"""
import sys, os
import pcbnew

FPDIR = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
PROJ = r"D:\Claude\TVCRocket\kicad\tvc_fc"


def load(lib_id):
    lib, name = lib_id.split(":")
    path = os.path.join(PROJ, lib + ".pretty")
    if not os.path.isdir(path):
        path = os.path.join(FPDIR, lib + ".pretty")
    return pcbnew.FootprintLoad(path, name)


def mm(v):
    return round(pcbnew.ToMM(v), 3)


if __name__ == "__main__":
    full = "-p" in sys.argv
    for lid in [a for a in sys.argv[1:] if a != "-p"]:
        fp = load(lid)
        if fp is None:
            print(lid, "NOT FOUND")
            continue
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False, False)
        pads = list(fp.Pads())
        nums = [p.GetNumber() for p in pads]
        print("%s: crtyd x[%s..%s] y[%s..%s] size %sx%s pads=%d zones=%d" % (
            lid, mm(bb.GetLeft()), mm(bb.GetRight()), mm(bb.GetTop()), mm(bb.GetBottom()),
            mm(bb.GetWidth()), mm(bb.GetHeight()), len(pads), len(list(fp.Zones()))))
        if full:
            for p in pads:
                pos = p.GetPosition()
                sz = p.GetSize(pcbnew.F_Cu) if p.IsOnLayer(pcbnew.F_Cu) else p.GetSize(pcbnew.B_Cu)
                att = {pcbnew.PAD_ATTRIB_SMD: "smd", pcbnew.PAD_ATTRIB_PTH: "pth", pcbnew.PAD_ATTRIB_NPTH: "npth"}.get(p.GetAttribute(), "?")
                dr = p.GetDrillSize()
                print("   pad %-4s (%7.3f,%7.3f) %sx%s %s drill %s" % (p.GetNumber(), mm(pos.x), mm(pos.y), mm(sz.x), mm(sz.y), att, mm(dr.x)))
        else:
            print("   pads:", " ".join(sorted(set(nums), key=lambda s: (len(s), s))))

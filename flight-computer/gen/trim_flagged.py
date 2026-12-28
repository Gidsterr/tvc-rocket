"""Remove only the copper KiCad's DRC flags as dangling (out/drc.json), vias only (their stubs are shared with real routes, so tracks are left alone)."""
import json, pcbnew, pcb
b = pcbnew.LoadBoard(pcb.PCB)
d = json.load(open(r"D:\Claude\TVCRocket\kicad\tvc_fc\out\drc.json"))
mm = lambda v: round(pcbnew.ToMM(v), 2)
tr = list(b.GetTracks())
kill = []
for v in d["violations"]:
    if v["type"] not in ("via_dangling", "track_dangling"):
        continue
    it = v["items"][0]; x, y = round(it["pos"]["x"], 2), round(it["pos"]["y"], 2)
    for t in tr:
        if v["type"] == "via_dangling" and t.GetClass() == "PCB_VIA" and (mm(t.GetX()), mm(t.GetY())) == (x, y):
            kill.append(t)
        if False and t.GetClass() == "PCB_TRACK" and t.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))):
            kill.append(t)
seen = set()
for k in kill:
    if id(k) not in seen:
        seen.add(id(k)); print("remove", k.GetClass(), k.GetNetname(), k.GetLayerName() if k.GetClass() == "PCB_TRACK" else "")
        b.Remove(k)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb.PCB, b)
pcb.write_project()

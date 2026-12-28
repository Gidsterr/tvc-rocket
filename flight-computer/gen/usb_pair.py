"""Rev 2.2 touch-up: pull USB D+/D- together where the parts allow (run once on the finished board)."""
import pcbnew, pcb
b = pcbnew.LoadBoard(pcb.PCB)
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x + 100), pcbnew.FromMM(y + 60))
key = lambda t: tuple(sorted([(round(pcbnew.ToMM(t.GetStart().x) - 100, 1), round(pcbnew.ToMM(t.GetStart().y) - 60, 1)),
                              (round(pcbnew.ToMM(t.GetEnd().x) - 100, 1), round(pcbnew.ToMM(t.GetEnd().y) - 60, 1))]))
ALL = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and "USB" in t.GetNetname()]   # listed once: the list breaks after a Remove
def cut(net, a, c):
    k = tuple(sorted([a, c]))
    hit = [t for t in ALL if t.GetNetname() == net and key(t) == k]
    assert len(hit) == 1, (net, a, c, len(hit))
    b.Remove(hit[0])
def add(net, pts):
    n = b.FindNet(net); assert n
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(pcbnew.FromMM(0.2)); t.SetLayer(pcbnew.F_Cu); t.SetNet(n); b.Add(t)
# D+ leaves the connector next to D- instead of 1.4 mm away
cut("/USB_DP_C", (50.8, 8.3), (50.8, 10.6)); cut("/USB_DP_C", (50.8, 10.6), (51.3, 11.1)); cut("/USB_DP_C", (51.3, 11.1), (55.7, 11.1))
add("/USB_DP_C", [(51.8, 8.3), (51.8, 10.6), (52.3, 11.1), (55.7, 11.1)])
# after the ESD chip D- runs 0.2 mm from D+
cut("/USB_DN_C", (56.6, 9.2), (57.3, 8.5)); cut("/USB_DN_C", (57.3, 8.5), (60.3, 8.5))
add("/USB_DN_C", [(56.6, 9.2), (57.0, 8.8), (59.7, 8.8), (60.0, 8.5), (60.3, 8.5)])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb.PCB, b)
pcb.write_project()

import os, symlib, design
symlib.EXTRA["tvc_fc"] = r"D:\Claude\TVCRocket\kicad\tvc_fc\tvc_fc.kicad_sym"
seen = set()
for p in design.P:
    if p["lib"] in seen: continue
    seen.add(p["lib"])
    pl = symlib.pins(symlib.get(p["lib"]))
    print(p["lib"], " ".join("%s/%s(%g,%g,%d)" % (q["number"], q["name"], q["x"], q["y"], q["angle"]) for q in pl))

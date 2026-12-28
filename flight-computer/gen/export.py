"""Export manufacturing files (run with KiCad's python): gerbers, drill, JLCPCB BOM + CPL, STEP, renders."""
import os, subprocess, csv, zipfile, collections
import pcbnew
import design, place

PROJ = r"D:\Claude\TVCRocket\kicad\tvc_fc"
OUT = os.path.join(PROJ, "out")
FAB = os.path.join(OUT, "fab")
KC = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
PCB = os.path.join(PROJ, "tvc_fc.kicad_pcb")
os.makedirs(FAB, exist_ok=True)


def run(*a):
    r = subprocess.run([KC] + list(a), capture_output=True, text=True)
    print(" ".join(a[:3]), "->", (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else "ok")


for f in os.listdir(FAB):
    os.remove(os.path.join(FAB, f))
run("pcb", "export", "gerbers", "-o", FAB + os.sep, "-l", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts",
    "--subtract-soldermask", "--no-protel-ext", PCB)
run("pcb", "export", "drill", "-o", FAB + os.sep, "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm",
    "--generate-map", "--map-format", "gerberx2", PCB)
with zipfile.ZipFile(os.path.join(OUT, "tvc_fc_gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(FAB)):
        z.write(os.path.join(FAB, f), f)
run("pcb", "export", "step", "-o", os.path.join(OUT, "tvc_fc.step"), "--subst-models", "--force", PCB)
run("sch", "export", "pdf", "-o", os.path.join(OUT, "tvc_fc_schematic.pdf"), os.path.join(PROJ, "tvc_fc.kicad_sch"))
run("pcb", "export", "pdf", "-o", os.path.join(OUT, "tvc_fc_layers.pdf"), "--mode-multipage", "-l", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.SilkS,F.Fab", "--include-border-title", PCB)

# ---- JLCPCB BOM and placement files ----
board = pcbnew.LoadBoard(PCB)
parts = {p["ref"]: p for p in design.P}
groups = collections.OrderedDict()
for p in design.P:
    if p["ref"][0] == "H" or p["ref"].startswith("TP"):
        continue
    key = (p["value"], p["fp"], p["lcsc"])
    groups.setdefault(key, []).append(p["ref"])
with open(os.path.join(OUT, "tvc_fc_bom_jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "LCSC verified"])
    for (val, fp, lcsc), refs in groups.items():
        w.writerow([val, ",".join(refs), fp.split(":")[1], lcsc.lstrip("*"), "" if not lcsc else ("NO - from memory, check" if lcsc.startswith("*") else "yes")])
with open(os.path.join(OUT, "tvc_fc_cpl_jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for fp in sorted(board.GetFootprints(), key=lambda q: q.GetReference()):
        ref = fp.GetReference()
        if ref[0] == "H" or ref.startswith("TP") or not any(pd.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for pd in fp.Pads()):
            continue
        pos = fp.GetPosition()
        w.writerow([ref, "%.3fmm" % (pcbnew.ToMM(pos.x) - place.OX), "%.3fmm" % (place.W - (pcbnew.ToMM(pos.y) - place.OY)), "Top", "%.0f" % (fp.GetOrientationDegrees() % 360)])
print("files:", sorted(os.listdir(OUT)))

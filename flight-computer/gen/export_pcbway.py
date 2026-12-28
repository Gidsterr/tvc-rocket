"""PCBWay order files (run with KiCad's python after export.py): plain RS-274X gerbers (no X2), mm drills,
PCBWay-format BOM with manufacturer part numbers, and a KiCad .pos centroid file."""
import os, subprocess, csv, zipfile, collections
import design

PROJ = r"D:\Claude\TVCRocket\kicad\tvc_fc"
OUT = os.path.join(PROJ, "out", "pcbway")
GB = os.path.join(OUT, "gerber")
KC = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
PCB = os.path.join(PROJ, "tvc_fc.kicad_pcb")
os.makedirs(GB, exist_ok=True)
for f in os.listdir(GB):
    os.remove(os.path.join(GB, f))

# LCSC number -> (manufacturer, manufacturer part number); each read off its jlcpcb.com/partdetail page 2026-11-15/24
MPN = {
    "C25744": ("UNI-ROYAL", "0402WGF1002TCE"), "C25741": ("UNI-ROYAL", "0402WGF1003TCE"), "C11702": ("UNI-ROYAL", "0402WGF1001TCE"),
    "C25092": ("UNI-ROYAL", "0402WGF220JTCE"), "C25905": ("UNI-ROYAL", "0402WGF5101TCE"), "C25779": ("UNI-ROYAL", "0402WGF3302TCE"),
    "C25117": ("UNI-ROYAL", "0402WGF4700TCE"), "C25076": ("UNI-ROYAL", "0402WGF1000TCE"), "C25900": ("UNI-ROYAL", "0402WGF4701TCE"),
    "C25879": ("UNI-ROYAL", "0402WGF2201TCE"), "C11626": ("UNI-ROYAL", "0402WGF5492TCE"), "C122548": ("UNI-ROYAL", "0402WGF3322TCE"),
    "C1525": ("Samsung", "CL05B104KO5NNNC"), "C52923": ("Samsung", "CL05A105KA5NQNC"), "C45783": ("Samsung", "CL21A226MAQNNNE"),
    "C2833309": ("KNSCHA", "RVT220UF10V67RV0037"),
    "C15127": ("Alpha & Omega", "AO3401A"), "C20917": ("Alpha & Omega", "AO3400A"), "C8598": ("Changjiang (CJ)", "B5819W SL"),
    "C151248": ("Littelfuse", "SMAJ9.0A"), "C408409": ("Sunlord", "MWSA0503S-3R3MT"), "C1002": ("Sunlord", "GZ1608D601TF"),
    "C2913202": ("Espressif", "ESP32-S3-WROOM-1-N16R8"), "C194919": ("Bosch", "BMI088"), "C5124834": ("Bosch", "BMP390"),
    "C97521": ("Winbond", "W25Q128JVSIQ"), "C116592": ("Texas Instruments", "TPS563201DDCR"), "C468250": ("Texas Instruments", "TPS563208DDCR"),
    "C7519": ("STMicroelectronics", "USBLC6-2SC6"), "C165948": ("Korean Hroparts", "TYPE-C-31-M-12"), "C94599": ("Jiangsu Huaneng", "MLT-8530"),
    "C431540": ("SHOU HAN", "MSK12C02"), "C231329": ("Omron", "B3U-1000P"), "C72043": ("Everlight", "19-217/GHC-YR1S2/3T"),
    "C2286": ("KENTO", "KT-0603R"), "C160404": ("JST", "SM04B-SRSS-TB(LF)(SN)"),
}
THT = {  # hand-solder parts: generic, PCBWay can source or leave them off
    "J1": ("Amass", "XT30U-M"), "J8": ("Phoenix Contact", "1725685"),
}


def run(*a):
    r = subprocess.run([KC] + list(a), capture_output=True, text=True)
    txt = (r.stdout + r.stderr).strip()
    print(" ".join(a[:3]), "->", txt.splitlines()[-1] if txt else "ok")
    assert r.returncode == 0, txt


run("pcb", "export", "gerbers", "-o", GB + os.sep, "-l", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts",
    "--subtract-soldermask", "--no-x2", "--no-netlist", PCB)
run("pcb", "export", "drill", "-o", GB + os.sep, "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm",
    "--excellon-separate-th", PCB)
zp = os.path.join(OUT, "tvc_fc_pcbway_gerbers.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(GB)):
        z.write(os.path.join(GB, f), f)
run("pcb", "export", "pos", "-o", os.path.join(OUT, "tvc_fc_pcbway_centroid.csv"), "--format", "csv", "--units", "mm", "--side", "front", PCB)

groups = collections.OrderedDict()
for p in design.P:
    if p["ref"][0] == "H" or p["ref"].startswith("TP"):
        continue
    groups.setdefault((p["value"], p["fp"], p["lcsc"]), []).append(p["ref"])
missing = []
with open(os.path.join(OUT, "tvc_fc_pcbway_bom.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Item #", "*Designator", "*Qty", "Manufacturer", "*Mfg Part #", "Description / Value", "*Package/Footprint", "Type", "Your Instructions / Notes"])
    for i, ((val, fp, lcsc), refs) in enumerate(groups.items(), 1):
        fpn = fp.split(":")[1]
        smd = lcsc != ""
        if smd:
            mfr, mpn = MPN.get(lcsc.lstrip("*"), ("", ""))
            if not mpn:
                missing.append(lcsc)
            note = "LCSC %s" % lcsc.lstrip("*")
        else:
            mfr, mpn = THT.get(refs[0], ("Generic", "2.54 mm pin header, %d-pin" % (3 if "1x03" in fpn else 2) if "PinHeader" in fpn else ""))
            note = "Through-hole. Assemble, or leave off and I will hand-solder."
        w.writerow([i, ",".join(refs), len(refs), mfr, mpn, val, fpn, "SMD" if smd else "THT", note])
assert not missing, "no MPN for %s" % missing
print("pcbway files:", sorted(os.listdir(OUT)))

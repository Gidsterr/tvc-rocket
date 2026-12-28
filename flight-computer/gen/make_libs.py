"""Build the project libraries tvc_fc.kicad_sym and tvc_fc.pretty (run with KiCad's python)."""
import os, shutil
import pcbnew
import symlib
from sexpr import dumps, findall, find, Q

PROJ = r"D:\Claude\TVCRocket\kicad\tvc_fc"
PRETTY = os.path.join(PROJ, "tvc_fc.pretty")
LCSC = r"D:\Claude\TVCRocket\kicad\lib_lcsc\lcsc.pretty"
os.makedirs(PRETTY, exist_ok=True)

# ---------- footprints taken from JLCPCB/EasyEDA, renamed and renumbered ----------
def take(src, newname, renum, descr):
    fp = pcbnew.FootprintLoad(LCSC, src)
    for p in fp.Pads():
        n = p.GetNumber()
        if n in renum:
            p.SetNumber(renum[n])
    for p in fp.Pads():
        if p.GetNumber() == "" and p.GetDrillSize().x > 0:   # plastic locating pegs: plain holes, no copper
            p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    fp.SetFPID(pcbnew.LIB_ID("tvc_fc", newname))
    fp.SetLibDescription(descr)
    path = os.path.join(PRETTY, newname + ".kicad_mod")
    if os.path.exists(path):
        os.remove(path)
    pcbnew.FootprintSave(PRETTY, fp)

# ---------- BMP390 footprint, drawn from Bosch datasheet rev 1.7 fig. 26 (top view) ----------
pads = {1: (0.25, -0.775), 2: (-0.25, -0.775), 3: (-0.775, -0.5), 4: (-0.775, 0), 5: (-0.775, 0.5),
        6: (-0.25, 0.775), 7: (0.25, 0.775), 8: (0.775, 0.5), 9: (0.775, 0), 10: (0.775, -0.5)}
txt = ['(footprint "Bosch_BMP390_LGA-10_2x2mm" (version 20240108) (generator "tvc_fc_gen") (layer "F.Cu")',
       ' (descr "Bosch BMP390 LGA-10 2.0x2.0x0.75mm, pads per datasheet BST-BMP390-DS002 rev1.7 fig.26; pin 1 = top row right (top view)")',
       ' (attr smd)',
       ' (property "Reference" "REF**" (at 0 -2.1 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))',
       ' (property "Value" "BMP390" (at 0 2.2 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))',
       ' (fp_rect (start -1 -1) (end 1 1) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
       ' (fp_circle (center 0.4 -0.4) (end 0.525 -0.4) (stroke (width 0.05) (type solid)) (fill none) (layer "F.Fab"))',
       ' (fp_rect (start -1.25 -1.25) (end 1.25 1.25) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
       ' (fp_line (start 1.15 -1.15) (end 1.15 -0.85) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
       ' (fp_line (start 1.15 -1.15) (end 0.55 -1.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
       ' (fp_line (start -1.15 1.15) (end -0.55 1.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
       ' (fp_line (start -1.15 -1.15) (end -0.55 -1.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
       ' (fp_line (start 1.15 1.15) (end 0.55 1.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
       ' (fp_circle (center 1.45 -1.0) (end 1.53 -1.0) (stroke (width 0.16) (type solid)) (fill none) (layer "F.SilkS"))']
for n, (x, y) in pads.items():
    w, h = (0.30, 0.25) if abs(x) > 0.5 else (0.25, 0.30)
    txt.append(' (pad "%d" smd rect (at %s %s) (size %s %s) (layers "F.Cu" "F.Paste" "F.Mask"))' % (n, x, y, w, h))
txt.append(')')
open(os.path.join(PRETTY, "Bosch_BMP390_LGA-10_2x2mm.kicad_mod"), "w", encoding="utf-8").write("\n".join(txt))

# MLT-8530 datasheet: + and - leads are the two pads on the side away from the sound port; other two are dummy pads
take("BUZ-SMD_4P-L8.5-W8.5-P8.50-BR", "Buzzer_MLT-8530", {"1": "1", "4": "2", "2": "", "3": ""},
     "MLT-8530 SMD magnetic buzzer 8.5x8.5mm, pad1=+ pad2=-, 2 dummy pads (JLCPCB C94599)")
take("SW-TH_MSK12C02", "SW_Slide_MSK12C02", {"4": ""}, "MSK12C02 SPDT slide switch, pin 2 common (JLCPCB C431540)")

# ---------- symbols ----------
def pin(typ, x, y, ang, name, num):
    return ('(pin %s line (at %s %s %s) (length 2.54) (name "%s" (effects (font (size 1.27 1.27)))) '
            '(number "%s" (effects (font (size 1.27 1.27)))))' % (typ, x, y, ang, name, num))

bmp = ['(symbol "BMP390" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
       '(property "Reference" "U" (at -7.62 11.43 0) (effects (font (size 1.27 1.27)) (justify left)))',
       '(property "Value" "BMP390" (at 1.27 11.43 0) (effects (font (size 1.27 1.27)) (justify left)))',
       '(property "Footprint" "tvc_fc:Bosch_BMP390_LGA-10_2x2mm" (at 0 -13.97 0) (effects (font (size 1.27 1.27)) (hide yes)))',
       '(property "Datasheet" "https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp390-ds002.pdf" (at 0 -16.51 0) (effects (font (size 1.27 1.27)) (hide yes)))',
       '(property "Description" "Barometric pressure sensor, SPI/I2C, LGA-10" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
       '(symbol "BMP390_0_1" (rectangle (start -7.62 10.16) (end 7.62 -10.16) (stroke (width 0.254) (type default)) (fill (type background))))',
       '(symbol "BMP390_1_1"',
       pin("power_in", -10.16, 7.62, 0, "VDD", 10), pin("power_in", -10.16, 5.08, 0, "VDDIO", 1),
       pin("input", -10.16, 0, 0, "SCK", 2), pin("input", -10.16, -2.54, 0, "SDI", 4), pin("input", -10.16, -5.08, 0, "~{CSB}", 6),
       pin("tri_state", 10.16, 0, 180, "SDO", 5), pin("output", 10.16, -2.54, 180, "INT", 7),
       pin("power_in", 10.16, 7.62, 180, "VSS", 3), pin("power_in", 10.16, 5.08, 180, "VSS", 8), pin("power_in", 10.16, 2.54, 180, "VSS", 9),
       '))']
bmi = symlib.get("Sensor_Motion:BMI088")
bmi[1] = Q("BMI088")
for sub in findall(bmi, "symbol"):
    for p in findall(sub, "pin"):
        if str(find(p, "number")[1]) in ("10", "15"):
            p[1] = "tri_state"
lib = '(kicad_symbol_lib (version 20241209) (generator "tvc_fc_gen") (generator_version "9.0")\n' + "\n".join(bmp) + "\n" + dumps(bmi) + "\n)\n"
open(os.path.join(PROJ, "tvc_fc.kicad_sym"), "w", encoding="utf-8").write(lib)
open(os.path.join(PROJ, "sym-lib-table"), "w").write('(sym_lib_table\n  (version 7)\n  (lib (name "tvc_fc")(type "KiCad")(uri "${KIPRJMOD}/tvc_fc.kicad_sym")(options "")(descr "TVC flight computer parts"))\n)\n')
open(os.path.join(PROJ, "fp-lib-table"), "w").write('(fp_lib_table\n  (version 7)\n  (lib (name "tvc_fc")(type "KiCad")(uri "${KIPRJMOD}/tvc_fc.pretty")(options "")(descr "TVC flight computer footprints"))\n)\n')
print("libs written:", os.listdir(PRETTY))

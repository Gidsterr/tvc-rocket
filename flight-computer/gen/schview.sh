#!/bin/sh
# Rebuild schematic, run ERC + netlist check, render to PNG. usage: schview.sh [scale]
cd /d/Claude/TVCRocket/kicad/gen || exit 1
PY="/c/Program Files/KiCad/10.0/bin/python.exe"; KC="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"
"$PY" sch.py || exit 1
"$KC" sch erc --severity-all -o ../tvc_fc/out/erc.rpt ../tvc_fc/tvc_fc.kicad_sch 2>&1 | head -1
grep -E "^\[|^    @" ../tvc_fc/out/erc.rpt | head -${2:-24}
"$KC" sch export netlist -o ../tvc_fc/tvc_fc.net ../tvc_fc/tvc_fc.kicad_sch >/dev/null 2>&1
"$PY" check_net.py ../tvc_fc/tvc_fc.net 2>&1 | tail -12
"$KC" sch export pdf -o ../tvc_fc/out/tvc_fc_schematic.pdf ../tvc_fc/tvc_fc.kicad_sch >/dev/null 2>&1
python -I -c "
import sys; sys.path.insert(0,'D:/Claude/pylib'); import pypdfium2 as pdfium
d = pdfium.PdfDocument('D:/Claude/TVCRocket/kicad/tvc_fc/out/tvc_fc_schematic.pdf'); im = d[0].render(scale=${1:-4}).to_pil()
im.save('D:/Claude/TVCRocket/kicad/tvc_fc/out/sch.png'); print(im.size)
"

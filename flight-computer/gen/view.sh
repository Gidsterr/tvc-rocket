#!/bin/sh
# Render the board to PNGs for review. usage: view.sh [layers]  (default: placement view)
cd /d/Claude/TVCRocket/kicad/tvc_fc || exit 1
KC="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"
LAYERS=${1:-F.Cu,F.CrtYd,F.Fab,Edge.Cuts}
NAME=${2:-view}
"$KC" pcb export pdf --mode-single -l "$LAYERS" --black-and-white -o out/$NAME.pdf tvc_fc.kicad_pcb >/dev/null 2>&1 || "$KC" pcb export pdf -l "$LAYERS" --black-and-white -o out/$NAME.pdf tvc_fc.kicad_pcb 2>&1 | tail -2
python -I -c "
import sys; sys.path.insert(0,'D:/Claude/pylib'); import pypdfium2 as pdfium
from PIL import ImageOps
d = pdfium.PdfDocument('out/$NAME.pdf'); im = d[0].render(scale=${3:-6}).to_pil().convert('L')
bb = ImageOps.invert(im).getbbox(); im = im.crop((bb[0]-10,bb[1]-10,bb[2]+10,bb[3]+10)); im.save('out/$NAME.png'); print(im.size)
"

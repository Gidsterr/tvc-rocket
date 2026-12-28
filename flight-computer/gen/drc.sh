#!/bin/sh
# Run KiCad's design rule check on a board and summarise. usage: drc.sh [file]
cd /d/Claude/TVCRocket/kicad/tvc_fc || exit 1
F=${1:-tvc_fc.kicad_pcb}
"/c/Program Files/KiCad/10.0/bin/kicad-cli.exe" pcb drc --severity-all --format json --units mm -o out/drc.json "$F" 2>&1 | tail -2
python -c "
import json,collections
d=json.load(open('out/drc.json'))
v=d.get('violations',[]); u=d.get('unconnected_items',[])
c=collections.Counter((x['severity'],x['type']) for x in v)
for k,n in sorted(c.items(), key=lambda t:-t[1]): print('%4d %s %s'%(n,k[0],k[1]))
print('violations',len(v),'unconnected',len(u))
for x in u[:12]: print('  UNCONNECTED', ' | '.join(i['description'][:60] for i in x['items']))
import sys
if len(sys.argv)>1:
    for x in v:
        if x['type']==sys.argv[1]: print('  ', x['description'][:90], '|', ' | '.join(i['description'][:50]+' @(%.2f,%.2f)'%(i['pos']['x']-100,i['pos']['y']-60) for i in x['items'])[:230])
" $2

"""Compare the netlist exported from the schematic with design.py. Usage: check_net.py tvc_fc.net"""
import sys
import design
from sexpr import parse, find, findall

tree = parse(open(sys.argv[1], encoding="utf-8").read())
got = {}
for n in findall(find(tree, "nets"), "net"):
    name = str(find(n, "name")[1]).lstrip("/")
    for node in findall(n, "node"):
        got[(str(find(node, "ref")[1]), str(find(node, "pin")[1]))] = name
want = {}
for p in design.P:
    for pin, net in p["pins"].items():
        want[(p["ref"], pin)] = net
bad = 0
for k, v in want.items():
    if got.get(k) != v:
        bad += 1
        print("MISMATCH", k, "want", v, "got", got.get(k))
for k, v in got.items():
    if k not in want and not v.startswith("unconnected-") and not k[0].startswith("#"):
        bad += 1
        print("EXTRA", k, v)
comps = findall(find(tree, "components"), "comp")
print("components in netlist:", len(comps), "design:", len(design.P), "pins checked:", len(want), "problems:", bad)

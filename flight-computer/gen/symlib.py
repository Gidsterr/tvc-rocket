"""Load symbols from KiCad libraries, flattening 'extends'."""
import copy, os
from sexpr import parse, find, findall, Q
SYMDIR = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
_cache = {}
EXTRA = {}  # libname -> path for project libs

def _lib(lib):
    if lib not in _cache:
        path = EXTRA.get(lib) or os.path.join(SYMDIR, lib + ".kicad_sym")
        tree = parse(open(path, encoding="utf-8").read())
        _cache[lib] = {s[1]: s for s in findall(tree, "symbol")}
    return _cache[lib]

def get(lib_id):
    lib, name = lib_id.split(":")
    s = copy.deepcopy(_lib(lib)[name])
    ext = find(s, "extends")
    if ext:
        parent = get(lib + ":" + ext[1])  # flattened parent, named lib:parent
        pname = ext[1]
        child_props = {p[1]: p for p in findall(s, "property")}
        out = parent
        out[1] = Q(name)
        # rename unit sub-symbols
        for sub in findall(out, "symbol"):
            sub[1] = Q(name + sub[1][len(pname):])
        # override properties
        newlist = []
        for e in out:
            if isinstance(e, list) and e and e[0] == "property" and e[1] in child_props:
                newlist.append(child_props.pop(e[1]))
            else:
                newlist.append(e)
        # add remaining child props before first sub-symbol
        idx = next((i for i, e in enumerate(newlist) if isinstance(e, list) and e and e[0] == "symbol"), len(newlist))
        for p in child_props.values():
            newlist.insert(idx, p); idx += 1
        s = newlist
    s[1] = Q(lib_id)
    return s

def pins(sym):
    """Return list of dict(number,name,type,x,y,angle,length,hidden,unit)."""
    res = []
    for sub in findall(sym, "symbol"):
        unit = int(sub[1].rsplit("_", 2)[1])
        for p in findall(sub, "pin"):
            at = find(p, "at")
            res.append(dict(number=str(find(p, "number")[1]), name=str(find(p, "name")[1]), type=p[1],
                            x=float(at[1]), y=float(at[2]), angle=int(float(at[3])) if len(at) > 3 else 0,
                            length=float(find(p, "length")[1]), hidden=("hide" in p) or (find(p,"hide") is not None and find(p,"hide")[1]=="yes"),
                            unit=unit))
    return res

"""Minimal KiCad 9 schematic connectivity extractor (wires, labels, junctions, pins).

Usage: python3 check_kicad_netlist.py <KiCad dir> <checks dir>
Builds nets from the .kicad_sch files (no KiCad install needed) and compares every
component pin with design.make_circuit() from <checks dir>. Power flags are reported
and ignored. Assumes the label-and-wire style of the generated revision A sheets
(no hierarchical labels, no buses).
"""
import math
import re
import sys
from collections import defaultdict
from pathlib import Path


def parse(text):
    tokens = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
    stack, cur = [], []
    for t in tokens:
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1] if t.startswith('"') else t)
    return cur[0]


def find(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def first(node, name):
    r = find(node, name)
    return r[0] if r else None


def prop(node, key):
    for p in find(node, "property"):
        if p[1] == key:
            return p[2]
    return None


def lib_pins(lib):
    """symbol name -> unit -> list of (number, x, y)."""
    out = {}
    for sym in find(lib, "symbol"):
        name = sym[1]
        units = defaultdict(list)
        for sub in find(sym, "symbol"):
            m = re.match(r".*_(\d+)_(\d+)$", sub[1])
            unit = int(m.group(1))
            for pin in find(sub, "pin"):
                at = first(pin, "at")
                num = first(pin, "number")[1]
                units[unit].append((num, float(at[1]), float(at[2])))
        out[name] = units
    return out


def key(x, y):
    return (round(x * 100), round(y * 100))


class DSU:
    def __init__(self):
        self.p = {}

    def f(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def u(self, a, b):
        self.p[self.f(a)] = self.f(b)


def on_segment(pt, a, b):
    (x, y), (x1, y1), (x2, y2) = pt, a, b
    if (x2 - x1) * (y - y1) != (y2 - y1) * (x - x1):
        return False
    return min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2)


def sheet_nets(path, sheetname, dsu, pins_out, labels_out, nc_out):
    root = parse(path.read_text())
    libs = lib_pins(first(root, "lib_symbols"))
    points = []  # (point, node id)
    wires = []
    for w in find(root, "wire"):
        pts = first(w, "pts")
        a, b = [key(float(p[1]), float(p[2])) for p in find(pts, "xy")]
        wid = (sheetname, "wire", len(wires))
        wires.append((a, b, wid))
        dsu.u((sheetname, "pt", a), wid)
        dsu.u((sheetname, "pt", b), wid)
    for j in find(root, "junction"):
        at = first(j, "at")
        points.append(key(float(at[1]), float(at[2])))
    for kind in ("label", "global_label"):
        for l in find(root, kind):
            at = first(l, "at")
            k = key(float(at[1]), float(at[2]))
            name = l[1] if kind == "global_label" else f"{sheetname}/{l[1]}"
            labels_out.append(((sheetname, "pt", k), name))
            points.append(k)
    for n in find(root, "no_connect"):
        at = first(n, "at")
        nc_out.add((sheetname, key(float(at[1]), float(at[2]))))
    for s in find(root, "symbol"):
        lib_id = first(s, "lib_id")
        if lib_id is None:
            continue
        lib_id = lib_id[1]
        at = first(s, "at")
        x, y, rot = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0
        unit = int(first(s, "unit")[1])
        mirror = first(s, "mirror")
        ref = prop(s, "Reference")
        for inst in find(first(s, "instances") or [], "project"):
            for pth in find(inst, "path"):
                ref = first(pth, "reference")[1]
        for num, px, py in libs[lib_id].get(unit, []) + libs[lib_id].get(0, []):
            py = -py
            if mirror is not None:
                if mirror[1] == "x":
                    py = -py
                else:
                    px = -px
            a = math.radians(-rot)
            rx = px * math.cos(a) - py * math.sin(a)
            ry = px * math.sin(a) + py * math.cos(a)
            k = key(x + rx, y + ry)
            pins_out.append(((sheetname, "pt", k), ref, int(num)))
            points.append(k)
    # Connect any point lying on a wire (endpoints or interior).
    for k in set(points):
        for a, b, wid in wires:
            if on_segment(k, a, b):
                dsu.u((sheetname, "pt", k), wid)
    # Wire endpoints touching another wire's interior.
    for a, b, wid in wires:
        for k in (a, b):
            for a2, b2, wid2 in wires:
                if wid2 != wid and on_segment(k, a2, b2):
                    dsu.u(wid, wid2)


def main(kicad_dir, checks_dir):
    sys.path.insert(0, checks_dir)
    from design import make_circuit

    kicad_dir = Path(kicad_dir)
    dsu = DSU()
    pins, labels, nc = [], [], set()
    for f in sorted(kicad_dir.glob("*.kicad_sch")):
        sheet_nets(f, f.stem, dsu, pins, labels, nc)
    names = defaultdict(set)
    for node, name in labels:
        names[dsu.f(node)].add(name)
    # Globally named nets merge across sheets.
    by_name = defaultdict(set)
    for root, ns in names.items():
        for n in ns:
            by_name[n].add(root)
    for n, roots in by_name.items():
        roots = list(roots)
        for r in roots[1:]:
            dsu.u(r, roots[0])
    names = defaultdict(set)
    for node, name in labels:
        names[dsu.f(node)].add(name)
    actual = {}
    groups = defaultdict(set)
    flags = [(n, r, k) for n, r, k in pins if r.startswith("#")]
    for node, ref, num in flags:
        print("power flag", ref, "on", sorted(names[dsu.f(node)]))
    pins = [x for x in pins if not x[1].startswith("#")]
    for node, ref, num in pins:
        if (ref, num) in actual:
            raise SystemExit(f"duplicate pin {ref}.{num}")
        r = dsu.f(node)
        actual[ref, num] = r
        groups[r].add((ref, num))
    nc_pins = {(ref, num) for node, ref, num in pins if (node[0], node[2]) in nc}

    c = make_circuit()
    expect = {}
    for p in c.packages:
        for pin, net in p.pins.items():
            expect[p.ref, pin] = net
    exp_groups = defaultdict(set)
    for pp, net in expect.items():
        if net is not None:
            exp_groups[net].add(pp)
    errors = []
    for pp, net in expect.items():
        if pp not in actual:
            errors.append(("missing pin", pp, net))
            continue
        r = actual[pp]
        if net is None:
            if len(groups[r]) > 1 or names[r]:
                errors.append(("should be NC", pp, sorted(groups[r])[:4], names[r]))
            elif pp not in nc_pins:
                errors.append(("NC pin without no-connect flag", pp))
            continue
        if groups[r] != exp_groups[net]:
            errors.append(("group mismatch", pp, net, len(groups[r]), len(exp_groups[net])))
        tails = {n.rsplit("/", 1)[-1] for n in names[r]}
        if names[r] and net not in tails and not net.startswith("ROW_BASE"):
            errors.append(("name mismatch", pp, net, names[r]))
    extra = set(actual) - set(expect)
    for pp in sorted(extra):
        errors.append(("extra pin", pp))
    print(f"pins in schematic: {len(actual)}, in model: {len(expect)}, "
          f"nets: {len(set(actual.values()))}, errors: {len(errors)}")
    for e in errors[:40]:
        print("  ", e)
    return not errors


if __name__ == "__main__":
    ok = main(sys.argv[1], sys.argv[2])
    sys.exit(0 if ok else 1)

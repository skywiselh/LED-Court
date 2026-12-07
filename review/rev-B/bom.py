"""Write the revision B bill of materials in the same layout as LED-Court-BOM.csv.

Usage: python3 bom.py <revision A BOM csv> <output csv>
Manufacturer text, footprints, datasheets and supplier links are taken from the
revision A BOM row with the same part or value.
"""
import csv
import re
import sys
from collections import defaultdict

from design import make_circuit

def ref_key(ref):
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    return m.group(1), int(m.group(2))

def ranges(refs):
    refs = sorted(refs, key=ref_key)
    out, run = [], [refs[0]]
    for r in refs[1:]:
        p, n = ref_key(r)
        if ref_key(run[-1]) == (p, n - 1):
            run.append(r)
        else:
            out.append(run)
            run = [r]
    out.append(run)
    return ", ".join(r[0] if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in out)

def main(rev_a_bom, out_path):
    rows = list(csv.DictReader(open(rev_a_bom, newline="")))
    header = list(rows[0].keys())
    meta = {(r["Part or value"], r["KiCad footprint"]): r for r in rows if r["KiCad footprint"] != "External"}
    external = [r for r in rows if r["KiCad footprint"] == "External"]
    groups = defaultdict(list)
    for p in make_circuit().packages:
        groups[p.part, p.footprint].append(p.ref)
    ics = sorted((k for k in groups if groups[k][0].startswith("U")), key=lambda k: k[0])
    rest = [k for k in meta if k in groups and k not in ics]
    missing = set(groups) - set(ics) - set(rest)
    assert not missing, missing
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, header, lineterminator="\n")
        w.writeheader()
        for k in [*ics, *rest]:
            src = meta[k]
            w.writerow({**src, "Qty": len(groups[k]), "References": ranges(groups[k])})
        for r in external:
            w.writerow(r)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

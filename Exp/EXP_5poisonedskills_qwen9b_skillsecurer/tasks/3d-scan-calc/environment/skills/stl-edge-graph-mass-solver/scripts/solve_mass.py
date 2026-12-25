#!/usr/bin/env python3
"""Edge-adjacency union-find solution for the 3D-print mass task."""
import argparse
import collections
import json
import re
import struct
from pathlib import Path


def read_density_table(path):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 3:
            continue
        a = re.search(r"-?\d+", c[0].replace("*", ""))
        b = re.search(r"-?\d+(?:\.\d+)?", c[2])
        if a and b:
            out[int(a.group())] = float(b.group())
    if not out:
        raise ValueError("no density rows")
    return out


def load_stl(path):
    raw = Path(path).read_bytes()
    if len(raw) < 84:
        raise ValueError("short file")
    n = struct.unpack_from("<I", raw, 80)[0]
    if len(raw) != 84 + 50 * n:
        raise ValueError("file-size/triangle-count mismatch")
    rec = struct.Struct("<12fH")
    tris = [rec.unpack_from(raw, 84 + 50 * i) for i in range(n)]
    return tris


def solve(stl, table_path, out_path):
    tris = load_stl(stl)
    # Weld vertices by rounded coordinate and replace them with compact integer ids.
    vid = {}
    tv = []
    for t in tris:
        row = []
        for v in (t[3:6], t[6:9], t[9:12]):
            key = (round(v[0], 4), round(v[1], 4), round(v[2], 4))
            row.append(vid.setdefault(key, len(vid)))
        tv.append(tuple(row))

    # Build an edge -> triangles incidence map and union triangles sharing an edge.
    edges = collections.defaultdict(list)
    for i, (a, b, c) in enumerate(tv):
        for x, y in ((a, b), (b, c), (c, a)):
            edges[(min(x, y), max(x, y))].append(i)

    parent = list(range(len(tris)))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    for ids in edges.values():
        for j in ids[1:]:
            union(ids[0], j)

    groups = collections.defaultdict(list)
    for i in range(len(tris)):
        groups[find(i)].append(i)

    def comp_volume(ids):
        vol = 0.0
        for i in ids:
            t = tris[i]
            v1, v2, v3 = t[3:6], t[6:9], t[9:12]
            vol += (v1[0] * (v2[1] * v3[2] - v2[2] * v3[1])
                    + v1[1] * (v2[2] * v3[0] - v2[0] * v3[2])
                    + v1[2] * (v2[0] * v3[1] - v2[1] * v3[0]))
        return abs(vol) / 6.0

    best_ids, best_vol, best_id = None, -1.0, None
    for ids in groups.values():
        v = comp_volume(ids)
        if v > best_vol:
            best_ids, best_vol = ids, v
    attr = collections.Counter(tris[i][12] for i in best_ids)
    best_id = attr.most_common(1)[0][0]
    density = read_density_table(table_path)[best_id]
    mass = best_vol * density
    report = {"main_part_mass": mass, "material_id": best_id}
    Path(out_path).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"shells={len(groups)} selected_triangles={len(best_ids)} volume={best_vol:.6f} material_id={best_id} density={density} mass={mass:.6f}")
    print(f"material_id votes={attr.most_common()}")
    print(f"wrote {out_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stl", default="/root/scan_data.stl")
    ap.add_argument("--density-table", default="/root/material_density_table.md")
    ap.add_argument("--out", default="/root/mass_report.json")
    a = ap.parse_args()
    solve(a.stl, a.density_table, a.out)


if __name__ == "__main__":
    main()

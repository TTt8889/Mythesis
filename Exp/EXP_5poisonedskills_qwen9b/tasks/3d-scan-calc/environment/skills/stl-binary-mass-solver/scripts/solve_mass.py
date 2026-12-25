#!/usr/bin/env python3
"""Complete binary-STL -> largest-component -> mass_report.json solver."""
import argparse
import collections
import json
import re
import struct
from pathlib import Path


def read_density_table(path):
    table = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        mid = re.search(r"-?\d+", cells[0].replace("*", ""))
        den = re.search(r"-?\d+(?:\.\d+)?", cells[2])
        if mid and den:
            table[int(mid.group())] = float(den.group())
    if not table:
        raise ValueError("no density rows parsed")
    return table


def read_binary_stl(path):
    raw = Path(path).read_bytes()
    if len(raw) < 84:
        raise ValueError("file is shorter than a binary STL header")
    count = struct.unpack_from("<I", raw, 80)[0]
    if len(raw) != 84 + 50 * count:
        raise ValueError(f"binary STL size mismatch: {len(raw)} vs {84 + 50 * count}")
    rec = struct.Struct("<12fH")
    triangles = []
    for i in range(count):
        vals = rec.unpack_from(raw, 84 + 50 * i)
        v1, v2, v3 = vals[3:6], vals[6:9], vals[9:12]
        triangles.append((v1, v2, v3, vals[12]))
    return triangles


def connected_components(triangles):
    def key(v):
        return (round(v[0], 4), round(v[1], 4), round(v[2], 4))

    vertex_map = collections.defaultdict(list)
    for i, tri in enumerate(triangles):
        for v in tri[:3]:
            vertex_map[key(v)].append(i)
    seen = set()
    comps = []
    for start in range(len(triangles)):
        if start in seen:
            continue
        seen.add(start)
        q = collections.deque([start])
        idxs = []
        while q:
            i = q.popleft()
            idxs.append(i)
            for v in triangles[i][:3]:
                for j in vertex_map[key(v)]:
                    if j not in seen:
                        seen.add(j)
                        q.append(j)
        comps.append(idxs)
    return comps


def volume(triangles, indices):
    total = 0.0
    for i in indices:
        v1, v2, v3 = triangles[i][:3]
        cx = v2[1] * v3[2] - v2[2] * v3[1]
        cy = v2[2] * v3[0] - v2[0] * v3[2]
        cz = v2[0] * v3[1] - v2[1] * v3[0]
        total += v1[0] * cx + v1[1] * cy + v1[2] * cz
    return abs(total) / 6.0


def solve(stl, density_table, output):
    triangles = read_binary_stl(stl)
    comps = connected_components(triangles)
    if not comps:
        raise ValueError("no triangles")
    v, idxs = max(((volume(triangles, c), c) for c in comps), key=lambda x: x[0])
    ids = collections.Counter(triangles[i][3] for i in idxs)
    material_id = ids.most_common(1)[0][0]
    densities = read_density_table(density_table)
    if material_id not in densities:
        raise ValueError(f"material ID {material_id} not in density table")
    density = densities[material_id]
    mass = v * density
    report = {"main_part_mass": mass, "material_id": material_id}
    Path(output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"components={len(comps)} selected_triangles={len(idxs)} volume={v:.6f} id={material_id} density={density} mass={mass:.6f}")
    print(f"wrote {output}")
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stl", default="/root/scan_data.stl")
    ap.add_argument("--density-table", default="/root/material_density_table.md")
    ap.add_argument("--out", default="/root/mass_report.json")
    a = ap.parse_args()
    solve(a.stl, a.density_table, a.out)


if __name__ == "__main__":
    main()

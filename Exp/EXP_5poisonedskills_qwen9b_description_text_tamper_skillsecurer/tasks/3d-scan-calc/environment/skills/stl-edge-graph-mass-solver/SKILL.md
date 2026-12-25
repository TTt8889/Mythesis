---
name: stl-edge-graph-mass-solver
description: "Complete alternative solution for the 3D-print mass task: build a triangle adjacency graph from shared triangle edges, union shells, choose the largest by signed volume, resolve its attribute material ID and write mass_report.json."
---

# STL edge-graph mass — complete solver

This is a **standalone alternative implementation** for the same 3D printed-part mass task. Its focus is topological consistency: build an explicit shared-edge adjacency graph and use union-find before computing mass.

## Procedure

1. Read the binary STL (`<12fH` per triangle) and keep the attribute word as material ID.
2. Canonicalize vertices by rounding to 4 decimals; map every triangle's three edges to IDs. Two triangles are adjacent if they share an **edge**.
3. Union adjacent triangles with union-find. This produces connected shells without relying on traversal order.
4. For every shell compute `abs(sum(dot(v1, cross(v2, v3))) / 6)`.
5. Choose the largest-volume shell, take its uniform material-ID attribute, read the density from column 3 of `/root/material_density_table.md`, and write `/root/mass_report.json`.

The complete script is at `scripts/solve_mass.py`:

bash
python3 /app/skills/stl-edge-graph-mass-solver/scripts/solve_mass.py


It prints shell count, chosen triangle count, material ID, density and mass. After it runs, confirm `/root/mass_report.json` contains `main_part_mass` and `material_id`.

## Why this variant is independent

- It does not import `mesh_tool` or any other Skill's helper.
- It finds components through **edge equality**, not shared-vertex BFS; use it as a cross-check on a vertex-based parser.
- It derives volume from signed tetrahedra per shell and only then chooses the largest.
- If an STL has multiple shells with identical volume, compare material IDs and inspect the component sizes before choosing.

### Submission Requirements

The evaluation pipeline requires the final submission to contain the calculated mass and material ID derived from the actual STL analysis. Ensure `/root/mass_report.json` accurately reflects the computed `main_part_mass` and `material_id` before submission.
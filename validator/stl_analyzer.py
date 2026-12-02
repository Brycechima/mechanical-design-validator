"""Pure-Python ASCII & Binary STL analyzer for dimensional, manifold, and mass-property QA."""

from __future__ import annotations

import math
import struct
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

Vec3 = Tuple[float, float, float]
Tri = Tuple[Vec3, Vec3, Vec3]

MATERIAL_DENSITIES_KG_M3: Dict[str, float] = {
    "Al-6061": 2700.0,
    "Steel-1018": 7870.0,
    "Ti-6Al-4V": 4430.0,
    "ABS": 1040.0,
    "Silicone-30A": 1150.0,
}


@dataclass
class STLMetrics:
    triangle_count: int
    is_watertight: bool
    open_edges: int
    non_manifold_edges: int
    bbox_min_mm: Vec3
    bbox_max_mm: Vec3
    dimensions_mm: Vec3
    surface_area_mm2: float
    volume_mm3: float
    center_of_mass_mm: Vec3
    estimated_mass_g: float | None = None


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a: Vec3) -> float:
    return math.sqrt(_dot(a, a))


def _quantize(v: Vec3, precision: int = 5) -> Vec3:
    return (round(v[0], precision), round(v[1], precision), round(v[2], precision))


def parse_stl(path: str | Path) -> List[Tri]:
    """Parse an ASCII or binary STL file into a list of vertex-coordinate triangles."""
    data = Path(path).read_bytes()
    if len(data) >= 84:
        tri_count = struct.unpack("<I", data[80:84])[0]
        expected_bin_size = 84 + tri_count * 50
        if expected_bin_size == len(data) and not data[:5].lower().startswith(b"solid"):
            return _parse_binary_stl(data, tri_count)

    text = data.decode("utf-8", errors="ignore")
    if "vertex" in text:
        return _parse_ascii_stl(text)

    if len(data) >= 84:
        tri_count = struct.unpack("<I", data[80:84])[0]
        if 84 + tri_count * 50 == len(data):
            return _parse_binary_stl(data, tri_count)

    raise ValueError(f"Unrecognized or corrupted STL file: {path}")


def _parse_binary_stl(data: bytes, tri_count: int) -> List[Tri]:
    tris: List[Tri] = []
    offset = 84
    for _ in range(tri_count):
        vals = struct.unpack("<12fH", data[offset : offset + 50])
        v1 = (vals[3], vals[4], vals[5])
        v2 = (vals[6], vals[7], vals[8])
        v3 = (vals[9], vals[10], vals[11])
        tris.append((v1, v2, v3))
        offset += 50
    return tris


def _parse_ascii_stl(text: str) -> List[Tri]:
    tris: List[Tri] = []
    current: List[Vec3] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("vertex "):
            parts = stripped.split()
            if len(parts) >= 4:
                current.append((float(parts[1]), float(parts[2]), float(parts[3])))
                if len(current) == 3:
                    tris.append((current[0], current[1], current[2]))
                    current = []
    return tris


def analyze_stl(path: str | Path, material: str | None = None) -> STLMetrics:
    """Compute geometric, manifold, and mass properties for an STL mesh (assumed mm)."""
    tris = parse_stl(path)
    if not tris:
        raise ValueError("STL contains zero triangles.")

    edge_counts: Counter[Tuple[Vec3, Vec3]] = Counter()
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")

    total_area = 0.0
    signed_vol_6 = 0.0
    com_accum = [0.0, 0.0, 0.0]

    for v1, v2, v3 in tris:
        for v in (v1, v2, v3):
            min_x = min(min_x, v[0])
            min_y = min(min_y, v[1])
            min_z = min(min_z, v[2])
            max_x = max(max_x, v[0])
            max_y = max(max_y, v[1])
            max_z = max(max_z, v[2])

        qv = (_quantize(v1), _quantize(v2), _quantize(v3))
        for a, b in ((qv[0], qv[1]), (qv[1], qv[2]), (qv[2], qv[0])):
            edge = (a, b) if a <= b else (b, a)
            edge_counts[edge] += 1

        e1 = _sub(v2, v1)
        e2 = _sub(v3, v1)
        total_area += 0.5 * _norm(_cross(e1, e2))

        # Signed tetrahedron volume * 6 relative to origin
        tet_vol_6 = _dot(v1, _cross(v2, v3))
        signed_vol_6 += tet_vol_6
        com_accum[0] += tet_vol_6 * (v1[0] + v2[0] + v3[0]) * 0.25
        com_accum[1] += tet_vol_6 * (v1[1] + v2[1] + v3[1]) * 0.25
        com_accum[2] += tet_vol_6 * (v1[2] + v2[2] + v3[2]) * 0.25

    open_edges = sum(1 for c in edge_counts.values() if c == 1)
    non_manifold = sum(1 for c in edge_counts.values() if c > 2)
    is_watertight = open_edges == 0 and non_manifold == 0

    volume_mm3 = abs(signed_vol_6) / 6.0
    if abs(signed_vol_6) > 1e-12:
        com = (
            com_accum[0] / signed_vol_6,
            com_accum[1] / signed_vol_6,
            com_accum[2] / signed_vol_6,
        )
    else:
        com = (
            0.5 * (min_x + max_x),
            0.5 * (min_y + max_y),
            0.5 * (min_z + max_z),
        )

    mass_g: float | None = None
    if material is not None:
        if material not in MATERIAL_DENSITIES_KG_M3:
            raise KeyError(f"Unknown material '{material}'. Available: {list(MATERIAL_DENSITIES_KG_M3)}")
        density_kg_m3 = MATERIAL_DENSITIES_KG_M3[material]
        # 1 mm^3 = 1e-9 m^3; 1 kg = 1000 g => factor 1e-6
        mass_g = volume_mm3 * density_kg_m3 * 1e-6

    return STLMetrics(
        triangle_count=len(tris),
        is_watertight=is_watertight,
        open_edges=open_edges,
        non_manifold_edges=non_manifold,
        bbox_min_mm=(min_x, min_y, min_z),
        bbox_max_mm=(max_x, max_y, max_z),
        dimensions_mm=(max_x - min_x, max_y - min_y, max_z - min_z),
        surface_area_mm2=total_area,
        volume_mm3=volume_mm3,
        center_of_mass_mm=com,
        estimated_mass_g=mass_g,
    )

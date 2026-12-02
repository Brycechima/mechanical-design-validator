"""Unit tests for STL geometry analysis, mechanical constraints, and AI hallucination detection."""

import tempfile
import unittest
from pathlib import Path

from validator.mechanics import LoadCase, audit_ai_proposal, audit_cantilever_beam
from validator.stl_analyzer import analyze_stl


def _write_box_stl(path: Path, lx: float, ly: float, lz: float, drop_last_tri: bool = False) -> None:
    """Write a watertight (or intentionally open) ASCII STL box from (0,0,0) to (lx,ly,lz)."""
    v = [
        (0, 0, 0), (lx, 0, 0), (lx, ly, 0), (0, ly, 0),
        (0, 0, lz), (lx, 0, lz), (lx, ly, lz), (0, ly, lz),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),  # bottom
        (4, 5, 6), (4, 6, 7),  # top
        (0, 1, 5), (0, 5, 4),  # front
        (2, 3, 7), (2, 7, 6),  # back
        (0, 4, 7), (0, 7, 3),  # left
        (1, 2, 6), (1, 6, 5),  # right
    ]
    if drop_last_tri:
        faces = faces[:-1]

    lines = ["solid box"]
    for a, b, c in faces:
        lines.append("  facet normal 0 0 0")
        lines.append("    outer loop")
        for idx in (a, b, c):
            x, y, z = v[idx]
            lines.append(f"      vertex {x} {y} {z}")
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append("endsolid box")
    path.write_text("\n".join(lines), encoding="utf-8")


class TestMechanicalDesignValidator(unittest.TestCase):
    def test_watertight_stl_volume_and_mass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stl_path = Path(tmp) / "block.stl"
            _write_box_stl(stl_path, 100.0, 20.0, 10.0)
            m = analyze_stl(stl_path, material="Al-6061")
            self.assertTrue(m.is_watertight)
            self.assertEqual(m.open_edges, 0)
            self.assertAlmostEqual(m.volume_mm3, 20000.0, places=2)
            # 20,000 mm^3 * 2700 kg/m^3 * 1e-6 = 54.0 g
            self.assertAlmostEqual(m.estimated_mass_g, 54.0, places=2)

    def test_non_watertight_stl_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stl_path = Path(tmp) / "broken.stl"
            _write_box_stl(stl_path, 50.0, 10.0, 10.0, drop_last_tri=True)
            m = analyze_stl(stl_path)
            self.assertFalse(m.is_watertight)
            self.assertGreater(m.open_edges, 0)

    def test_cantilever_beam_pass_and_ai_hallucination_catch(self) -> None:
        case = LoadCase(
            length_mm=120.0,
            width_mm=20.0,
            height_mm=12.0,
            tip_load_n=150.0,
            material="Al-6061",
            min_fos=2.0,
            max_deflection_mm=1.0,
        )
        gt = audit_cantilever_beam(case)
        self.assertTrue(gt.passed)

        # AI claims an unphysical stress value (10 MPa instead of ~37.5 MPa)
        audit = audit_ai_proposal(case, {"claimed_stress_mpa": 10.0, "claimed_fos": gt.factor_of_safety})
        self.assertFalse(audit["physically_valid"])
        self.assertEqual(len(audit["ai_hallucinations"]), 1)

    def test_cantilever_fos_violation_detected(self) -> None:
        case = LoadCase(
            length_mm=200.0,
            width_mm=10.0,
            height_mm=5.0,
            tip_load_n=500.0,
            material="ABS",
            min_fos=2.0,
            max_deflection_mm=2.0,
        )
        gt = audit_cantilever_beam(case)
        self.assertFalse(gt.passed)
        self.assertGreaterEqual(len(gt.violations), 1)


if __name__ == "__main__":
    unittest.main()

"""Deterministic mechanical engineering constraint checks and AI solution auditing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class MaterialSpec:
    name: str
    density_kg_m3: float
    yield_strength_mpa: float
    youngs_modulus_gpa: float


MATERIALS: Dict[str, MaterialSpec] = {
    "Al-6061": MaterialSpec("Al-6061", 2700.0, 276.0, 68.9),
    "Steel-1018": MaterialSpec("Steel-1018", 7870.0, 370.0, 205.0),
    "Ti-6Al-4V": MaterialSpec("Ti-6Al-4V", 4430.0, 880.0, 113.8),
    "ABS": MaterialSpec("ABS", 1040.0, 40.0, 2.3),
}


@dataclass
class LoadCase:
    length_mm: float
    width_mm: float
    height_mm: float
    tip_load_n: float
    material: str = "Al-6061"
    min_fos: float = 2.0
    max_deflection_mm: float = 1.0


@dataclass
class DesignAuditResult:
    passed: bool
    max_bending_stress_mpa: float
    factor_of_safety: float
    tip_deflection_mm: float
    mass_g: float
    violations: List[str] = field(default_factory=list)


def audit_cantilever_beam(case: LoadCase) -> DesignAuditResult:
    """Evaluate rectangular cantilever beam bending stress, FoS, deflection, and mass."""
    if case.material not in MATERIALS:
        raise KeyError(f"Unknown material '{case.material}'.")
    if min(case.length_mm, case.width_mm, case.height_mm) <= 0:
        raise ValueError("Beam dimensions must be strictly positive.")
    if case.tip_load_n < 0:
        raise ValueError("Tip load must be non-negative.")

    mat = MATERIALS[case.material]
    # Second moment of area I = b * h^3 / 12 (mm^4)
    moment_i_mm4 = (case.width_mm * (case.height_mm ** 3)) / 12.0
    c_mm = case.height_mm / 2.0
    # Bending moment M = F * L (N*mm)
    moment_n_mm = case.tip_load_n * case.length_mm
    # Stress sigma = M * c / I (N/mm^2 = MPa)
    max_stress_mpa = (moment_n_mm * c_mm) / moment_i_mm4 if moment_n_mm > 0 else 0.0
    fos = (mat.yield_strength_mpa / max_stress_mpa) if max_stress_mpa > 0 else float("inf")

    # Tip deflection delta = F * L^3 / (3 * E * I); E in GPa -> 1000 N/mm^2
    e_mpa = mat.youngs_modulus_gpa * 1000.0
    deflection_mm = (case.tip_load_n * (case.length_mm ** 3)) / (3.0 * e_mpa * moment_i_mm4)

    volume_mm3 = case.length_mm * case.width_mm * case.height_mm
    mass_g = volume_mm3 * mat.density_kg_m3 * 1e-6

    violations: List[str] = []
    if fos < case.min_fos:
        violations.append(
            f"Factor of Safety {fos:.2f} is below minimum required {case.min_fos:.2f} "
            f"(stress {max_stress_mpa:.2f} MPa vs yield {mat.yield_strength_mpa:.1f} MPa)."
        )
    if deflection_mm > case.max_deflection_mm:
        violations.append(
            f"Tip deflection {deflection_mm:.3f} mm exceeds limit {case.max_deflection_mm:.3f} mm."
        )

    return DesignAuditResult(
        passed=len(violations) == 0,
        max_bending_stress_mpa=round(max_stress_mpa, 4),
        factor_of_safety=round(fos, 4) if fos != float("inf") else fos,
        tip_deflection_mm=round(deflection_mm, 4),
        mass_g=round(mass_g, 4),
        violations=violations,
    )


def audit_ai_proposal(
    case: LoadCase,
    ai_claims: Dict[str, Any],
    rel_tol: float = 0.05,
) -> Dict[str, Any]:
    """Cross-check an AI-generated engineering solution against deterministic physics."""
    gt = audit_cantilever_beam(case)
    discrepancies: List[str] = []

    checks = [
        ("claimed_stress_mpa", gt.max_bending_stress_mpa, "Bending stress (MPa)"),
        ("claimed_fos", gt.factor_of_safety, "Factor of Safety"),
        ("claimed_deflection_mm", gt.tip_deflection_mm, "Tip deflection (mm)"),
        ("claimed_mass_g", gt.mass_g, "Mass (g)"),
    ]

    for key, actual, label in checks:
        if key in ai_claims and ai_claims[key] is not None:
            claimed = float(ai_claims[key])
            denom = max(abs(actual), 1e-9)
            rel_err = abs(claimed - actual) / denom
            if rel_err > rel_tol:
                discrepancies.append(
                    f"{label} mismatch: AI claimed {claimed:.4f}, physics ground truth is {actual:.4f} "
                    f"(error {rel_err * 100:.1f}% > {rel_tol * 100:.1f}%)."
                )

    return {
        "physically_valid": gt.passed and len(discrepancies) == 0,
        "design_passed": gt.passed,
        "ground_truth": {
            "max_bending_stress_mpa": gt.max_bending_stress_mpa,
            "factor_of_safety": gt.factor_of_safety,
            "tip_deflection_mm": gt.tip_deflection_mm,
            "mass_g": gt.mass_g,
        },
        "design_violations": gt.violations,
        "ai_hallucinations": discrepancies,
    }

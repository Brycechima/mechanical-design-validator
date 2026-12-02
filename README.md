# Mechanical Design Validator

Deterministic CAD/STL geometry QA, mechanical constraint verification, and AI-solution auditing toolkit in pure Python.

Designed for validating mechanical assemblies, checking physical tolerances, and catching hallucinated stress/mass/deflection claims in AI-generated engineering solutions.

## Capabilities

- **STL Geometry & Manifold QA (`validator/stl_analyzer.py`)**
  - Parses ASCII and binary `.stl` meshes
  - Computes signed volume (divergence theorem), surface area, bounding-box dimensions, and center of mass
  - Detects open boundary edges and non-manifold topology defects
  - Estimates component mass from engineering material densities (`Al-6061`, `Steel-1018`, `Ti-6Al-4V`, `ABS`, `Silicone-30A`)
- **Mechanical Constraint & AI Auditor (`validator/mechanics.py`)**
  - Evaluates cantilever bending stress ($\sigma = M c / I$), Factor of Safety ($\text{FoS} = \sigma_y / \sigma_{\max}$), and Euler-Bernoulli tip deflection ($\delta = F L^3 / 3 E I$)
  - Cross-checks AI-proposed numerical claims (`claimed_stress_mpa`, `claimed_fos`, `claimed_deflection_mm`, `claimed_mass_g`) against deterministic physics ground truth
- **Containerized Execution (`Dockerfile`)**
  - Zero external runtime dependencies; runs cleanly in Python 3.12+ or Docker

## Quick Start

```bash
# Run unit tests
python -m unittest discover -s tests -v

# Validate an STL mesh and mechanical load specification
python -m validator.cli --stl part.stl --material Al-6061 --spec load_case.json
```

## Example Output

```json
{
  "mechanical_audit": {
    "physically_valid": false,
    "design_passed": true,
    "ground_truth": {
      "max_bending_stress_mpa": 37.5,
      "factor_of_safety": 7.36,
      "tip_deflection_mm": 0.4354,
      "mass_g": 77.76
    },
    "design_violations": [],
    "ai_hallucinations": [
      "Bending stress (MPa) mismatch: AI claimed 10.0000, physics ground truth is 37.5000 (error 73.3% > 5.0%)."
    ]
  }
}
```

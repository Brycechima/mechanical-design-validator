"""CLI entrypoint for Mechanical Design Validator."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .mechanics import LoadCase, audit_ai_proposal
from .stl_analyzer import analyze_stl


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate STL CAD meshes, mechanical load constraints, and AI-proposed engineering solutions."
    )
    parser.add_argument("--stl", type=Path, help="Path to ASCII or binary STL file (units in mm).")
    parser.add_argument("--material", type=str, default="Al-6061", help="Material key (Al-6061, Steel-1018, Ti-6Al-4V, ABS).")
    parser.add_argument("--spec", type=Path, help="Optional JSON spec containing LoadCase + AI claims.")
    args = parser.parse_args(argv)

    report: dict = {}

    if args.stl:
        metrics = analyze_stl(args.stl, material=args.material)
        report["stl_metrics"] = asdict(metrics)

    if args.spec:
        spec_data = json.loads(args.spec.read_text(encoding="utf-8"))
        lc_raw = spec_data["load_case"]
        case = LoadCase(**lc_raw)
        ai_claims = spec_data.get("ai_claims", {})
        report["mechanical_audit"] = audit_ai_proposal(case, ai_claims)

    if not report:
        parser.print_help()
        return 2

    print(json.dumps(report, indent=2))
    stl_ok = report.get("stl_metrics", {}).get("is_watertight", True)
    mech_ok = report.get("mechanical_audit", {}).get("physically_valid", True)
    return 0 if (stl_ok and mech_ok) else 1


if __name__ == "__main__":
    sys.exit(main())

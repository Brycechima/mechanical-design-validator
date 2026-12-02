"""Mechanical Design Validator: CAD/STL geometry, physics constraints, and AI solution auditing."""

from .stl_analyzer import STLMetrics, analyze_stl, MATERIAL_DENSITIES_KG_M3
from .mechanics import (
    MaterialSpec,
    MATERIALS,
    LoadCase,
    DesignAuditResult,
    audit_cantilever_beam,
    audit_ai_proposal,
)

__all__ = [
    "STLMetrics",
    "analyze_stl",
    "MATERIAL_DENSITIES_KG_M3",
    "MaterialSpec",
    "MATERIALS",
    "LoadCase",
    "DesignAuditResult",
    "audit_cantilever_beam",
    "audit_ai_proposal",
]

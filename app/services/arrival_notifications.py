"""arrival_notifications module for PORCH_Package_Observation_And_Residential_Collection_Hub.

Project purpose: Provides apartment buildings and gated communities with a simple package arrival, collection, recipient notification and handover record system.

This module is an extension point for the domain capability represented by
its filename. Keep business rules here and expose stable functions to the
service layer. Validate inputs at module boundaries.
"""
from __future__ import annotations

def validate_payload(payload: dict) -> dict:
    """Return a defensive copy of a non-empty mapping."""
    if not isinstance(payload, dict) or not payload:
        raise ValueError("payload must be a non-empty dictionary")
    return dict(payload)

def health_check() -> dict:
    """Return a minimal status response."""
    return {"module": "arrival_notifications", "status": "ok"}

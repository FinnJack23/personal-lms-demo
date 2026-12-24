"""Stateless, per-visitor isolated Cloud Run demonstration layer for Personal LMS.

Runs strictly in Tier 0 deterministic offline mode using synthetic fixtures
(CCNA Objective 2.2 pack, Build Week routes drill, and sanitized workflow
templates harvested from ``personal-lms-command-center``). Trellis governance
roles (Caretaker/Tender) remain intentionally separate per ADR-0008.
"""

from __future__ import annotations

DEMO_VERSION = "0.2.0-cloudrun"
EXECUTION_MODE = "tier0_deterministic_offline"

__all__ = ["DEMO_VERSION", "EXECUTION_MODE"]

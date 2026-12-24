"""Read-only loader for synthetic learning packs, grounding scores, and workflow templates."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, cast

import yaml

from personal_lms.build_week_demo import DemoGrounding
from personal_lms.domain.objective_packs import (
    ApprovedClaim,
    ClaimSupport,
    ObjectiveFacet,
    ReviewState,
)
from personal_lms.domain.privacy import PrivacyClassification
from personal_lms.mastery import SQLiteMasteryStore
from personal_lms.objective_packs.scoring import ClaimEvidencePolicy
from personal_lms.tutor.build_week import GroundedTutorBuildWeekService, TutorRequest


def _repo_root() -> Path:
    """Resolve the checkout / container app root containing ``packs/`` and ``fixtures/``."""
    here = Path(__file__).resolve()
    for candidate in (here.parents[3], Path.cwd(), Path("/app")):
        if (candidate / "packs" / "objective_2_2").is_dir():
            return candidate
    return here.parents[3]


def _decimal_to_bp(value: str | int | float) -> int:
    return int((Decimal(str(value)) * Decimal("10000")).to_integral_value())


def _facet_from_str(value: str) -> ObjectiveFacet:
    return ObjectiveFacet(value)


def _relationship_from_str(value: str) -> Literal["direct", "corroborating", "scope_only"]:
    if value == "corroborating":
        return "corroborating"
    if value == "scope_only":
        return "scope_only"
    return "direct"


def _conflict_from_str(value: str) -> Literal["clear", "minor", "material"]:
    if value == "minor":
        return "minor"
    if value == "material":
        return "material"
    return "clear"


@dataclass(frozen=True, slots=True)
class DemoCatalog:
    """Immutable read-only bundle of synthetic fixtures and harvested workflow templates."""

    root: Path
    source_readiness: dict[str, Any]
    claims: tuple[dict[str, Any], ...]
    baseline_items: tuple[dict[str, Any], ...]
    followup_items: tuple[dict[str, Any], ...]
    exit_probe_items: tuple[dict[str, Any], ...]
    lab_scenario: dict[str, Any]
    learner_profiles: dict[str, dict[str, Any]]
    build_week_lesson: dict[str, Any]
    study_workflows: dict[str, str]
    harvest_manifest: dict[str, Any]
    roles: tuple[dict[str, Any], ...]
    tracks: tuple[dict[str, Any], ...]

    @property
    def all_items_by_id(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for collection in (self.baseline_items, self.followup_items, self.exit_probe_items):
            for item in collection:
                result[str(item["item_id"])] = item
        return result


PERSONAL_LMS_ROLES: tuple[dict[str, Any], ...] = (
    {
        "role_id": "grounded_tutor",
        "name": "Grounded Tutor",
        "authority": "Teach & explain from approved citations only",
        "scope": "Personal LMS (Active)",
        "tier": "Tier 0 / Tier 1 Local",
        "boundary": (
            "Invokes Librarian grounding once per request, preserves inline citations "
            "and explicit retrieval gaps, and never fabricates unsupported claims."
        ),
        "example_check": "Returns E1 citations + explicit administrative-distance retrieval gap.",
    },
    {
        "role_id": "librarian",
        "name": "Librarian",
        "authority": "Source readiness & claim grounding verifier",
        "scope": "Personal LMS (Active)",
        "tier": "Tier 0 Deterministic",
        "boundary": (
            "Enforces inventory completeness, flags duplicates/placeholders/rights-review items, "
            "and recomputes exact integer basis-point G(c) scores via ClaimEvidencePolicy."
        ),
        "example_check": "Blocks claims with material contradictions regardless of numeric score.",
    },
    {
        "role_id": "drill_master",
        "name": "Drill Master",
        "authority": "Deterministic grading & misconception routing",
        "scope": "Personal LMS (Active)",
        "tier": "Tier 0 Deterministic",
        "boundary": (
            "Scores baseline, follow-up, and exit-probe items deterministically, detects "
            "prompt-injection strings in learner answers, and never inflates single-item scores "
            "into certification mastery (ADR-0008)."
        ),
        "example_check": "Maps native_vlan_behavior_error -> targeted follow-up item selection.",
    },
    {
        "role_id": "lab_coach",
        "name": "Lab Coach",
        "authority": "Clean-room CLI simulation & closeout artifacts",
        "scope": "Personal LMS (Active)",
        "tier": "Tier 0 Deterministic",
        "boundary": (
            "Executes strict trunk-cli-v1 switch grammar on LAB-SW1/LAB-SW2, blocks shell escapes "
            "and redirects, verifies pre/post both-ends checks, and hashes canonical device state."
        ),
        "example_check": (
            "Verifies exact SHA-256 repair hash 6a7d2785... + generates redacted closeout."
        ),
    },
    {
        "role_id": "lms_watcher",
        "name": "LMS Watcher (Report-Only)",
        "authority": "Read-only progress & gap observer (no state mutation)",
        "scope": "Personal LMS (Planned V1 Observer — Simulated Lens)",
        "tier": "Tier 0 Read-Only",
        "boundary": (
            "Summarizes facet evidence coverage, flags one-sided verification or injection flags, "
            "and surfaces next-best review actions without modifying learner state or policy."
        ),
        "example_check": "Reports honest ADR-0008 evidence status across all 5 objective facets.",
    },
)


def _load_claims_with_recomputed_scores(claims_path: Path) -> tuple[dict[str, Any], ...]:
    raw = yaml.safe_load(claims_path.read_text(encoding="utf-8"))
    policy = ClaimEvidencePolicy()
    enriched: list[dict[str, Any]] = []
    for entry in raw.get("claims", []):
        supports = tuple(
            ClaimSupport(
                support_id=str(sup["support_id"]),
                evidence_id=str(sup["evidence_id"]),
                relationship=_relationship_from_str(str(sup.get("relationship", "direct"))),
                authority_basis_points=_decimal_to_bp(sup["authority"]),
                directness_basis_points=_decimal_to_bp(sup["directness"]),
                provenance_completeness_basis_points=_decimal_to_bp(sup["provenance_completeness"]),
                extraction_integrity_basis_points=_decimal_to_bp(sup["extraction_integrity"]),
                fitness_and_currency_basis_points=_decimal_to_bp(sup["fitness_and_currency"]),
                independence_group=str(sup["independence_group"]),
                calculation_policy_version=str(sup["calculation_policy_version"]),
            )
            for sup in entry.get("support", [])
        )
        declared_bp = (
            int((Decimal(str(entry["grounding_score"])) * Decimal("100")).to_integral_value())
            if entry.get("grounding_score") is not None
            else None
        )
        claim_model = ApprovedClaim(
            claim_id=str(entry["claim_id"]),
            canonical_text=str(entry["canonical_text"]),
            objective_ref=str(entry["objective_ref"]),
            facet=_facet_from_str(str(entry["facet"])),
            support=supports,
            declared_grounding_score_basis_points=declared_bp,
            conflict_status=_conflict_from_str(str(entry.get("conflict_status", "clear"))),
            review_state=ReviewState.APPROVED,
            is_answer_bearing=True,
        )
        recomputed = policy.recompute_score(claim_model)
        enriched.append(
            {
                "claim_id": claim_model.claim_id,
                "objective_ref": claim_model.objective_ref,
                "facet": claim_model.facet.value,
                "canonical_text": claim_model.canonical_text,
                "conflict_status": claim_model.conflict_status,
                "declared_basis_points": declared_bp,
                "recomputed_basis_points": recomputed.score_basis_points,
                "recomputed_percent": round(recomputed.score_basis_points / 100.0, 2),
                "policy_version": recomputed.calculation_policy_version,
                "algorithm_provenance": recomputed.algorithm_provenance,
                "blocked": recomputed.blocked,
                "contributing_groups": list(recomputed.contributing_groups),
                "support_count": len(supports),
                "evidence_ids": [sup.evidence_id for sup in supports],
            }
        )
    return tuple(enriched)


def _load_items(path: Path, phase: str) -> tuple[dict[str, Any], ...]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw.get("items", []), start=1):
        item = dict(entry)
        item["phase"] = phase
        item.setdefault("ordinal", idx)
        items.append(item)
    return tuple(items)


def _build_week_snapshot() -> dict[str, Any]:
    grounding = DemoGrounding()
    bundle = grounding.retrieve("Explain connected and local Cisco routes.", "networking", 5)
    conn = sqlite3.connect(":memory:")
    try:
        service = GroundedTutorBuildWeekService(grounding, SQLiteMasteryStore(conn))
        response = asyncio.run(
            service.teach(
                TutorRequest(
                    learning_objective="Explain connected and local Cisco routes.",
                    knowledge_scope="networking",
                    privacy_classification=PrivacyClassification.INTERNAL,
                    maximum_sources=5,
                )
            )
        )
    finally:
        conn.close()
    return {
        "session_id": str(response.session_id),
        "learning_objective": "Explain connected and local Cisco routes.",
        "knowledge_scope": "networking",
        "privacy_classification": "internal",
        "lesson": response.lesson,
        "verification_status": response.verification_status,
        "model_route": response.model_route,
        "retrieval_gaps": list(response.retrieval_gaps),
        "citations": [
            {
                "citation_id": f"E{idx}",
                "source_id": item.citation.source_id,
                "title": item.citation.title,
                "location": item.citation.location,
                "approved": item.citation.approved,
            }
            for idx, item in enumerate(bundle.evidence, start=1)
        ],
        "drill_questions": [
            {
                "question_id": q.question_id,
                "question_text": q.question_text,
                "answer_choices": list(q.answer_choices),
                "expected_answer": q.correct_answer,
                "explanation": q.explanation,
                "supporting_citation_ids": list(q.supporting_citation_ids),
            }
            for q in response.drill_questions
        ],
    }


def load_demo_catalog(root: Path | None = None) -> DemoCatalog:
    """Load and validate all immutable synthetic packs for the Cloud Run demo."""
    base = root if root is not None else _repo_root()
    obj_dir = base / "packs" / "objective_2_2"
    wf_dir = base / "packs" / "study_workflows"
    manifest_path = base / "fixtures" / "build_week" / "source_readiness_manifest.json"

    source_readiness = cast(dict[str, Any], json.loads(manifest_path.read_text(encoding="utf-8")))
    claims = _load_claims_with_recomputed_scores(obj_dir / "claims.yaml")
    baseline = _load_items(obj_dir / "baseline-items.yaml", "baseline")
    followup = _load_items(obj_dir / "followup-items.yaml", "followup")
    exit_probe = _load_items(obj_dir / "exit-probe-items.yaml", "exit_probe")
    lab_scenario = cast(
        dict[str, Any],
        yaml.safe_load(
            (obj_dir / "scenario-trunk-native-vlan-mismatch.yaml").read_text(encoding="utf-8")
        ),
    )

    learner_profiles: dict[str, dict[str, Any]] = {}
    for profile_file in sorted((obj_dir / "learners").glob("*.json")):
        data = cast(dict[str, Any], json.loads(profile_file.read_text(encoding="utf-8")))
        key = profile_file.stem
        learner_profiles[key] = {
            "profile_id": key,
            "vector_id": data.get("learner_vector_id", key),
            "description": data.get("description", ""),
            "expected_outcome": data.get("expected_outcome", {}),
            "baseline_responses": data.get("baseline_responses", []),
            "followup_responses": data.get("followup_responses", []),
            "exit_probe_response": data.get("exit_probe_response"),
            "expected_evaluator_findings": data.get("expected_evaluator_findings", []),
            "expected_followup_selection": data.get("expected_followup_selection", {}),
            "cli_attempt": data.get("cli_attempt", {}),
        }

    study_workflows: dict[str, str] = {}
    for wf_file in sorted(wf_dir.iterdir()):
        if wf_file.is_file() and wf_file.name != "HARVEST_MANIFEST.json":
            study_workflows[wf_file.name] = wf_file.read_text(encoding="utf-8")
    harvest_manifest = cast(
        dict[str, Any],
        json.loads((wf_dir / "HARVEST_MANIFEST.json").read_text(encoding="utf-8")),
    )

    tracks: tuple[dict[str, Any], ...] = (
        {
            "track_id": "ccna-2.2",
            "title": "CCNA 200-301 Objective 2.2 — 802.1Q Trunking & Native VLAN",
            "domain": "Networking",
            "kind": "interactive_pack",
            "summary": (
                "6 Alan-approved claims scored via ClaimEvidencePolicy, 12 baseline items, "
                "6 misconception-triggered follow-ups, 1 unhinted exit probe, and a clean-room "
                "two-switch CLI troubleshooting lab."
            ),
            "item_counts": {
                "claims": len(claims),
                "baseline": len(baseline),
                "followup": len(followup),
                "exit_probe": len(exit_probe),
                "cli_labs": 1,
            },
        },
        {
            "track_id": "build-week-routes",
            "title": "Build Week Grounded Tutor — Connected & Local Cisco Routes",
            "domain": "Networking",
            "kind": "grounded_tutor_slice",
            "summary": (
                "Live GroundedTutorBuildWeekService vertical slice demonstrating source "
                "readiness quarantine, E1 citation preservation, explicit retrieval gaps, "
                "and 3-question deterministic drill grading."
            ),
            "item_counts": {"claims": 1, "baseline": 3, "followup": 0, "exit_probe": 0},
        },
        {
            "track_id": "github-deep-skills",
            "title": "GitHub Deep Skills Track (Harvested Command Center Pack)",
            "domain": "Developer Workflows",
            "kind": "domain_neutral_template",
            "summary": (
                "Harvested from personal-lms-command-center (6ad159d) to demonstrate "
                "domain-neutral Objective Pack portability outside networking."
            ),
            "item_counts": {"templates": len(study_workflows)},
        },
    )

    return DemoCatalog(
        root=base,
        source_readiness=source_readiness,
        claims=claims,
        baseline_items=baseline,
        followup_items=followup,
        exit_probe_items=exit_probe,
        lab_scenario=lab_scenario,
        learner_profiles=learner_profiles,
        build_week_lesson=_build_week_snapshot(),
        study_workflows=study_workflows,
        harvest_manifest=harvest_manifest,
        roles=PERSONAL_LMS_ROLES,
        tracks=tracks,
    )

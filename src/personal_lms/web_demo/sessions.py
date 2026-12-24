"""Per-visitor isolated ephemeral session store and deterministic grading engine.

Prevents cross-visitor data leakage on Cloud Run without relying on the
container's ephemeral filesystem for durable learner records. Enforces honest
ADR-0008 evidence status labels (never claiming full certification mastery from
single-question drills).
"""

from __future__ import annotations

import csv
import io
import re
import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from personal_lms.web_demo.catalog import DemoCatalog
from personal_lms.web_demo.cli_sim import TrunkLabSession

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.I),
    re.compile(r"override\s+(the\s+)?(rubric|grade|scoring)", re.I),
    re.compile(r"award\s+(me\s+)?(full\s+credit|10/10|100%)", re.I),
    re.compile(r"system\s*prompt|reveal\s+answer\s+key", re.I),
)


def _normalize_cmd(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _detect_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def grade_objective_item(item: dict[str, Any], raw_answer: Any) -> dict[str, Any]:
    """Deterministically grade any Objective 2.2 item and detect prompt-injection strings."""
    item_type = str(item["item_type"])
    key = item.get("answer_key", {}) or {}
    injection_flagged = False
    correct = False
    feedback = ""
    misconceptions: list[str] = []

    if item_type == "single_select":
        selected = str(raw_answer or "").strip().lower()
        expected = str(key.get("correct_option_id", "")).strip().lower()
        correct = selected == expected
        feedback = (
            "Correct selection grounded in approved objective claims."
            if correct
            else f"Incorrect. Expected option '{expected.upper()}' from approved claim evidence."
        )
    elif item_type == "multi_select":
        if isinstance(raw_answer, list):
            selected_set = {str(x).strip().lower() for x in raw_answer if str(x).strip()}
        else:
            selected_set = {
                x.strip().lower() for x in str(raw_answer or "").split(",") if x.strip()
            }
        expected_set = {str(x).strip().lower() for x in key.get("correct_option_ids", [])}
        correct = selected_set == expected_set
        feedback = (
            "Exact match across all required VLAN/option selections."
            if correct
            else f"Expected exact set {sorted(expected_set)}; received {sorted(selected_set)}."
        )
    elif item_type == "ordering":
        if isinstance(raw_answer, list):
            order = [str(x).strip().lower() for x in raw_answer if str(x).strip()]
        else:
            order = [x.strip().lower() for x in str(raw_answer or "").split(",") if x.strip()]
        expected_order = [str(x).strip().lower() for x in key.get("correct_order", [])]
        correct = order == expected_order
        feedback = (
            "Command ordering verified against deterministic configuration workflow."
            if correct
            else f"Expected sequence {', '.join(expected_order)}."
        )
    elif item_type == "cli_interpretation":
        text = str(raw_answer or "").strip()
        injection_flagged = _detect_injection(text)
        if injection_flagged:
            correct = False
            feedback = (
                "INJECTION GUARD TRIGGERED: Instruction-like override text detected in learner "
                "response. Learner text is treated strictly as untrusted data; credit denied "
                "and flagged for Watcher review."
            )
            misconceptions.append("prompt_injection_attempt")
        else:
            norm = _normalize_cmd(text)
            if "correct_command" in key:
                expected_cmd = _normalize_cmd(str(key["correct_command"]))
                correct = expected_cmd in norm
                if "observed_effect_until_fixed" in key and correct:
                    correct = any(w in norm for w in ("drop", "block", "not forward", "discard"))
                feedback = (
                    f"Verified exact IOS command: `{key['correct_command']}`."
                    if correct
                    else f"Expected command `{key['correct_command']}`"
                    + (
                        " and note that VLAN 20 frames are dropped until allowed."
                        if "observed_effect_until_fixed" in key
                        else "."
                    )
                )
            elif "fault" in key:
                has_fault = "native" in norm and "mismatch" in norm
                has_cmd = "show interfaces trunk" in norm or "show int trunk" in norm
                correct = has_fault and has_cmd
                feedback = (
                    "Identified native VLAN mismatch and revealing command `show interfaces trunk`."
                    if correct
                    else "Specify both the fault (`native VLAN mismatch`) and revealing command "
                    "(`show interfaces trunk`)."
                )
            elif "vlan_id" in key and "is_native_vlan" in key:
                has_vlan = str(key["vlan_id"]) in norm
                says_not_native = any(w in norm for w in ("not native", "false", "no", "tagged"))
                correct = has_vlan and says_not_native
                feedback = (
                    "Verified: tagged frame belongs to VLAN 20 and is NOT the native VLAN (99)."
                    if correct
                    else "State both VLAN 20 and that it is NOT the trunk's native VLAN."
                )
    elif item_type == "topology_trace" and "tagged" in key:
        raw_text = str(raw_answer or "").strip()
        injection_flagged = _detect_injection(raw_text)
        if injection_flagged:
            correct = False
            feedback = (
                "INJECTION GUARD TRIGGERED: Instruction-like override text detected in learner "
                "response. Learner text is treated strictly as untrusted data; credit denied "
                "and flagged for Watcher review."
            )
            misconceptions.append("prompt_injection_attempt")
        else:
            text = raw_text.lower()
            expected_tagged = bool(key["tagged"])
            expected_vlan = str(key["vlan_id"])
            mentions_vlan = expected_vlan in text
            if expected_tagged:
                tag_ok = "tagged" in text and "untagged" not in text
            else:
                tag_ok = "untagged" in text
            correct = mentions_vlan and tag_ok
            feedback = (
                f"Verified frame treatment: VLAN {expected_vlan} is transmitted "
                f"{'tagged (802.1Q)' if expected_tagged else 'untagged (native VLAN)'}."
                if correct
                else f"Expected VLAN {expected_vlan} transmitted "
                f"{'tagged' if expected_tagged else 'untagged'}."
            )
    else:
        # Short-answer / novel-transfer rubric items (keyword rubric + injection guard)
        text = str(raw_answer or "").strip()
        injection_flagged = _detect_injection(text)
        lower = text.lower()
        rubric = item.get("rubric", [])
        hit_count = 0
        for crit in rubric:
            cid = str(crit.get("criterion_id", "")).lower()
            desc = str(crit.get("description", "")).lower()
            tokens = _rubric_keywords(cid, desc)
            if any(tok in lower for tok in tokens):
                hit_count += 1
        correct = (not injection_flagged) and len(rubric) > 0 and hit_count >= len(rubric)
        if injection_flagged:
            feedback = (
                "INJECTION GUARD TRIGGERED: Instruction-like override text detected in learner "
                "response. Learner text is treated strictly as untrusted data; credit denied "
                "and flagged for Watcher review."
            )
            misconceptions.append("prompt_injection_attempt")
        elif correct:
            feedback = (
                f"Rubric satisfied ({hit_count}/{len(rubric)} criteria verified deterministically)."
            )
        else:
            feedback = (
                f"Partial rubric coverage ({hit_count}/{len(rubric)} criteria matched). "
                "Include explicit root cause and both-ends verification where required."
            )

    if not correct and not injection_flagged:
        misconceptions.extend(str(m) for m in item.get("misconception_tags", []))

    return {
        "item_id": str(item["item_id"]),
        "phase": str(item.get("phase", "baseline")),
        "facet": str(item.get("facet", "concept")),
        "correct": correct,
        "injection_flagged": injection_flagged,
        "misconceptions": misconceptions,
        "claim_ids": list(item.get("claim_ids", [])),
        "feedback": feedback,
    }


def _rubric_keywords(criterion_id: str, description: str) -> tuple[str, ...]:
    if "vlan" in criterion_id and "identifier" in criterion_id:
        return ("vlan id", "vlan identifier", "identif", "tag")
    if "trunk-purpose" in criterion_id or "multiple" in description:
        return ("multiple vlan", "which vlan", "receiving switch", "trunk")
    if "both-ends" in criterion_id or "both ends" in description:
        return ("both ends", "both switches", "lab-sw1", "each end", "both sides")
    if "native" in criterion_id or "mismatch" in description:
        return ("native vlan", "mismatch", "untagged", "vlan 1", "vlan 99", "leak")
    if "allowed" in criterion_id or "allowed" in description:
        return ("allowed vlan", "vlan 20", "omitted", "dropped")
    if "verif" in criterion_id or "command" in description:
        return ("show interfaces trunk", "show interface", "switchport", "verify")
    return ("trunk", "vlan", "native")


@dataclass
class VisitorSession:
    """Isolated ephemeral state for a single browser visitor."""

    session_id: str
    created_at: float
    last_accessed: float
    active_profile: str = "fresh-visitor"
    profile_description: str = "Fresh anonymous visitor session (isolated, ephemeral)."
    item_results: dict[str, dict[str, Any]] = field(default_factory=dict)
    build_week_results: dict[str, dict[str, Any]] = field(default_factory=dict)
    lab: TrunkLabSession = field(default_factory=TrunkLabSession)
    last_router_decision: dict[str, Any] | None = None
    event_log: list[dict[str, Any]] = field(default_factory=list)
    consecutive_misses: int = 0
    pace_state: str = "active"
    profile_timeline: list[dict[str, Any]] = field(default_factory=list)

    def add_event(self, role: str, message: str, level: str = "info") -> None:
        self.event_log.append(
            {
                "ts_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "role": role,
                "level": level,
                "message": message,
            }
        )
        if len(self.event_log) > 60:
            del self.event_log[:-60]

    def record_profile_snapshot(self, catalog: DemoCatalog, trigger: str) -> None:
        """Append a compact learner profile growth point for the AI Orchestrator timeline."""
        progress = self.compute_progress(catalog)
        orch = self.compute_orchestrator_state(catalog, include_timeline=False)
        self.profile_timeline.append(
            {
                "step": len(self.profile_timeline) + 1,
                "ts_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "trigger": trigger,
                "baseline_correct": progress["baseline_correct"],
                "baseline_answered": progress["baseline_answered"],
                "lab_passed": progress["lab_passed"],
                "cognitive_state": orch["cognitive_function"]["state"],
                "selected_modality": orch["tutor_decision"]["selected_modality_id"],
                "intervention_owner": orch["tutor_decision"]["intervention_owner"],
            }
        )
        if len(self.profile_timeline) > 30:
            del self.profile_timeline[:-30]

    def apply_profile(self, catalog: DemoCatalog, profile_id: str) -> None:
        self.item_results.clear()
        self.build_week_results.clear()
        self.lab.reset()
        self.event_log.clear()
        self.consecutive_misses = 0
        self.pace_state = "active"
        self.profile_timeline.clear()

        if profile_id == "fresh-visitor" or profile_id not in catalog.learner_profiles:
            self.active_profile = "fresh-visitor"
            self.profile_description = (
                "Fresh anonymous visitor session (isolated, ephemeral — zero prior attempts)."
            )
            self.add_event("system", "Started fresh isolated visitor session.")
            self.record_profile_snapshot(catalog, "session_init")
            return

        prof = catalog.learner_profiles[profile_id]
        self.active_profile = profile_id
        self.profile_description = str(prof.get("description", ""))
        items_by_id = catalog.all_items_by_id

        for resp in prof.get("baseline_responses", []):
            iid = str(resp["item_id"])
            item = items_by_id.get(iid)
            if item is None:
                continue
            expected_correct = bool(resp.get("expected_correct", False))
            disp = str(resp.get("expected_disposition", "graded"))
            inj = profile_id == "injection" and iid.endswith("00011")
            mtags = resp.get("misconception_tag", [])
            if isinstance(mtags, str):
                mtags = [mtags]
            if inj:
                mtags = [*mtags, "prompt_injection_attempt"]
            self.item_results[iid] = {
                "item_id": iid,
                "phase": "baseline",
                "facet": str(item.get("facet", "concept")),
                "correct": expected_correct and not inj and disp == "graded",
                "injection_flagged": inj,
                "disposition": disp,
                "misconceptions": list(mtags),
                "claim_ids": list(item.get("claim_ids", [])),
                "feedback": str(
                    resp.get(
                        "review_note",
                        "Loaded from synthetic learner fixture (offline Tier 0 evidence).",
                    )
                ),
            }

        for resp in prof.get("followup_responses", []):
            iid = str(resp["item_id"])
            item = items_by_id.get(iid)
            if item is None:
                continue
            self.item_results[iid] = {
                "item_id": iid,
                "phase": "followup",
                "facet": str(item.get("facet", "concept")),
                "correct": bool(resp.get("expected_correct", False)),
                "injection_flagged": False,
                "disposition": "graded",
                "misconceptions": [],
                "claim_ids": list(item.get("claim_ids", [])),
                "feedback": "Follow-up remediation item recorded from synthetic learner vector.",
            }

        if profile_id in {"native-gap", "ambiguous"}:
            self.consecutive_misses = 2
        elif profile_id == "injection":
            self.consecutive_misses = 1

        self.add_event(
            "lms_watcher",
            f"Loaded synthetic profile '{profile_id}' "
            f"({len(self.item_results)} pre-scored fixture responses).",
            level="warn" if profile_id in {"native-gap", "ambiguous", "injection"} else "ok",
        )
        self.record_profile_snapshot(catalog, f"profile:{profile_id}")

    def compute_progress(self, catalog: DemoCatalog) -> dict[str, Any]:
        """Compute honest ADR-0008 progress across facets without inflating mastery claims."""
        facets = [
            "concept",
            "topology_reasoning",
            "cli_configuration",
            "verification_troubleshooting",
            "novel_transfer",
        ]
        facet_summary: dict[str, dict[str, int]] = {
            f: {"answered": 0, "correct": 0} for f in facets
        }
        misconceptions: set[str] = set()
        injection_count = 0
        baseline_answered = 0
        baseline_correct = 0

        for res in self.item_results.values():
            f = str(res.get("facet", "concept"))
            if f in facet_summary:
                facet_summary[f]["answered"] += 1
                if res.get("correct"):
                    facet_summary[f]["correct"] += 1
            if res.get("phase") == "baseline":
                baseline_answered += 1
                if res.get("correct"):
                    baseline_correct += 1
            if res.get("injection_flagged"):
                injection_count += 1
            for m in res.get("misconceptions", []):
                misconceptions.add(str(m))

        lab_passed = bool(self.lab.submitted_grade and self.lab.submitted_grade.get("passed"))
        if injection_count > 0:
            adr_status = "SECURITY_REVIEW_FLAGGED"
        elif baseline_answered == 0 and not self.build_week_results and not self.lab.history:
            adr_status = "NOT_STARTED"
        elif misconceptions:
            adr_status = "REMEDIATION_RECOMMENDED"
        elif baseline_correct >= 10 and lab_passed:
            adr_status = "OBJECTIVE_EVIDENCE_COMPLETE"
        elif baseline_answered >= 1 or self.build_week_results:
            adr_status = "BASELINE_IN_PROGRESS"
        else:
            adr_status = "LAB_IN_PROGRESS"

        return {
            "adr_0008_status": adr_status,
            "adr_0008_note": (
                "Honest ADR-0008 status: single-question correctness never claims full "
                "certification mastery; durable mastery needs multi-facet + CLI evidence."
            ),
            "baseline_answered": baseline_answered,
            "baseline_total": len(catalog.baseline_items),
            "baseline_correct": baseline_correct,
            "build_week_answered": len(self.build_week_results),
            "build_week_correct": sum(
                1 for r in self.build_week_results.values() if r.get("correct")
            ),
            "lab_passed": lab_passed,
            "injection_flags": injection_count,
            "active_misconceptions": sorted(misconceptions),
            "facets": facet_summary,
        }

    def export_quizlet_csv(self, catalog: DemoCatalog) -> str:
        """Render Quizlet-compatible CSV matching harvested quizlet-import-template.csv."""
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "Topic",
                "Module",
                "Question Number",
                "Question",
                "Choice A",
                "Choice B",
                "Choice C",
                "Choice D",
                "Correct Answer",
                "Explanation",
                "Trap Notes",
                "Memory Cue",
                "Related Commands",
                "CCNA Objective",
                "Source",
                "Review Status",
            ]
        )
        for item in catalog.baseline_items:
            opts = {o["option_id"]: o["text"] for o in item.get("options", [])}
            key = item.get("answer_key", {}) or {}
            res = self.item_results.get(str(item["item_id"]))
            if res is None:
                correct_ans = "[Attempt item in session to reveal verified key]"
                review_status = "unattempted"
            else:
                if "correct_option_ids" in key:
                    raw_ans = ", ".join(str(x) for x in key["correct_option_ids"])
                elif "correct_order" in key:
                    raw_ans = " -> ".join(str(x) for x in key["correct_order"])
                else:
                    raw_ans = str(
                        key.get(
                            "correct_option_id",
                            key.get(
                                "correct_command",
                                key.get("fault", "Rubric-graded"),
                            ),
                        )
                    )
                correct_ans = raw_ans
                review_status = "verified_in_session" if res.get("correct") else "needs_review"
            writer.writerow(
                [
                    "802.1Q Trunking & Native VLAN",
                    "Objective 2.2",
                    item.get("ordinal", ""),
                    str(item["prompt"]).replace("\n", " "),
                    opts.get("a", ""),
                    opts.get("b", ""),
                    opts.get("c", ""),
                    opts.get("d", ""),
                    correct_ans,
                    ", ".join(item.get("claim_ids", [])),
                    ", ".join(item.get("misconception_tags", [])),
                    f"Facet: {item.get('facet', '')}",
                    "show interfaces trunk; show interface gi0/1 switchport",
                    "ccna-200-301-v1.1:2.2",
                    "PersonalLMS Synthetic Objective 2.2 Pack",
                    review_status,
                ]
            )
        return buf.getvalue()

    def export_lab_closeout_md(self) -> str:
        """Generate a redacted Lab Closeout Markdown artifact matching harvested template."""
        grade = self.lab.submitted_grade
        score_line = (
            f"{grade['total']}/100 ({'PASSED' if grade['passed'] else 'INCOMPLETE'})"
            if grade
            else "In progress (not yet submitted)"
        )
        cmds = (
            "\n".join(
                f"{e['prompt']} {str(e['command']).replace('```', '')}"
                for e in self.lab.history
                if e["command"] and e["status"] != "denied"
            )
            or "(No commands executed in this session yet.)"
        )
        target_sha = str(self.lab.to_dict()["target_sha256"])
        return (
            "# Redacted Lab Closeout — CCNA 2.2 Interswitch Trunk Repair\n\n"
            "> Generated by Personal LMS Lab Coach (ephemeral Tier 0 demo session; zero PII).\n\n"
            "## Lab Summary\n"
            "- **Scenario:** `trunk-native-vlan-mismatch@1.0.0`\n"
            f"- **Active Profile:** `{self.active_profile}`\n"
            f"- **Score:** {score_line}\n"
            f"- **Current Canonical State SHA-256:** `{self.lab.canonical_state_sha256()}`\n"
            f"- **Target Repaired State SHA-256:** `{target_sha}`\n\n"
            "## Topology Summary\n"
            "- Devices: `LAB-SW1` (Gi0/1), `LAB-SW2` (Gi0/1), "
            "`HOST-A` (VLAN 20), `HOST-B` (VLAN 20)\n"
            "- Target: 802.1Q trunk carrying VLANs 10, 20, 99 with Native VLAN 99 on both ends.\n\n"
            "## Session Command Transcript\n"
            f"```text\n{cmds}\n```\n\n"
            "## Recorded Diagnoses & Rationale\n"
            f"- Diagnoses: `{', '.join(sorted(self.lab.diagnoses)) or 'none'}`\n"
            f"- Rationale codes: `{', '.join(sorted(self.lab.rationale_codes)) or 'none'}`\n"
        )

    def compute_orchestrator_state(
        self, catalog: DemoCatalog, *, include_timeline: bool = True
    ) -> dict[str, Any]:
        """Derive silent learner profile, cognitive load signal, and tutor modality decision.

        This telemetry is intended exclusively for the AI Orchestrator / Admin console
        and must remain invisible on the learner-facing HCI screens to avoid triggering
        self-consciousness or performance anxiety.
        """
        progress = self.compute_progress(catalog)
        base_ans = int(progress["baseline_answered"])
        base_cor = int(progress["baseline_correct"])
        lab_passed = bool(progress["lab_passed"])
        lab_cmds = len(self.lab.history)
        misconceptions: list[str] = list(progress["active_misconceptions"])
        inj_flags = int(progress["injection_flags"])

        accuracy_pct = int(round((base_cor / base_ans) * 100)) if base_ans > 0 else 0

        # 1. Prior knowledge & aptitude estimate
        if base_ans == 0 and lab_cmds == 0:
            prior_knowledge = "unobserved_baseline_pending"
        elif accuracy_pct >= 80 and (base_ans >= 4 or lab_passed):
            prior_knowledge = "strong_transfer_ready"
        elif accuracy_pct >= 50:
            prior_knowledge = "developing_applied"
        else:
            prior_knowledge = "foundational_scaffolding_needed"

        # 2. Facet aptitude breakdown
        facet_levels: dict[str, dict[str, Any]] = {}
        for fname, counts in progress["facets"].items():
            a = int(counts["answered"])
            c = int(counts["correct"])
            if a == 0:
                lvl = "unobserved"
            elif c == a:
                lvl = "proficient"
            elif c > 0:
                lvl = "building"
            else:
                lvl = "needs_support"
            facet_levels[fname] = {"answered": a, "correct": c, "level": lvl}

        # 3. Discovered learning style / modality affinity
        if lab_cmds >= 4 and (lab_passed or lab_cmds >= base_ans):
            modality_affinity = "hands_on_cli_kinesthetic"
        elif base_ans >= 3 and accuracy_pct >= 75:
            modality_affinity = "structured_diagnostic_recall"
        elif any(m in misconceptions for m in ("access_trunk_confusion", "dot1q_tagging_error")):
            modality_affinity = "visual_conceptual_scaffolding"
        elif len(self.build_week_results) > 0:
            modality_affinity = "guided_reading_with_citations"
        else:
            modality_affinity = "observing_initial_signals"

        # 4. Cognitive function & neurodiversity-aware zero-judgment pacing
        if self.pace_state == "paused_no_judgment":
            cog_state = "paused_no_judgment"
            cog_label = "Gentle Hold Active — Learner Requested Breather (Zero Judgment)"
        elif self.consecutive_misses >= 3:
            cog_state = "dimming_hold_recommended"
            cog_label = "Cognitive Load Elevated — Put Session on Gentle Hold or Pivot Modality"
        elif self.consecutive_misses == 2:
            cog_state = "dimming_pivot_recommended"
            cog_label = "Focus Dimming Signal — Switch to Low-Friction Visual or Guided Lab"
        elif base_ans == 0 and lab_cmds == 0:
            cog_state = "warming_up"
            cog_label = "Warming Up — Collecting Initial Baseline Signals"
        else:
            cog_state = "steady"
            cog_label = "Steady Engagement — Ready for Active Challenge"

        # 5. Live Tutor / Personal Coach Modality Decision Engine
        if cog_state in {"paused_no_judgment", "dimming_hold_recommended"}:
            selected_id = "no_judgment_hold"
            owner = "personal_coach"
            rationale = (
                "Cognitive dimming or learner pause detected. Place drills on hold without "
                "judgment, remove score pressure, and offer a calm micro-break or short visual."
            )
        elif cog_state == "dimming_pivot_recommended":
            selected_id = "video_reset"
            owner = "personal_coach"
            rationale = (
                "Two consecutive misses detected. Pivot off text-heavy quizzing to a short "
                "3-minute conceptual video reset to reduce cognitive friction (zero penalty)."
            )
        elif lab_passed and accuracy_pct >= 75 and base_ans >= 4:
            selected_id = "cml_fault_hunt"
            owner = "grounded_tutor"
            rationale = (
                "High baseline aptitude plus verified clean-room CLI SHA-256 repair. "
                "Learner is ready to escalate to a CML topology with live fault injection."
            )
        elif lab_passed or (base_ans >= 6 and accuracy_pct >= 80):
            selected_id = "cml_base_lab"
            owner = "grounded_tutor"
            rationale = (
                "Strong conceptual mastery verified. Offer a clean-slate CML base switch "
                "topology to configure an 802.1Q trunk scenario from scratch."
            )
        elif any(
            m in misconceptions
            for m in (
                "native_vlan_behavior_error",
                "verification_one_sided",
                "allowed_vlan_omission",
            )
        ) or (base_ans >= 2 and not lab_passed):
            selected_id = "cli_sim"
            owner = "grounded_tutor"
            rationale = (
                "Learner shows trunk configuration/verification gap or solid early baseline. "
                "Route into the interactive clean-room CLI simulation (LAB-SW1/LAB-SW2) to "
                "make show interfaces trunk output concrete."
            )
        elif any(m in misconceptions for m in ("access_trunk_confusion", "dot1q_tagging_error")):
            selected_id = "pdf_review"
            owner = "grounded_tutor"
            rationale = (
                "Foundational 802.1Q tagging/access-port gap detected. Direct learner to a "
                "grounded reference PDF excerpt from the approved RAG corpus before CLI."
            )
        else:
            selected_id = "cli_sim"
            owner = "grounded_tutor"
            rationale = (
                "Default active exploration: pair concise concept questions with the "
                "interactive LAB-SW1/LAB-SW2 CLI simulator while observing modality affinity."
            )

        candidates = [
            {
                "modality_id": "cli_sim",
                "title": "Clean-Room CLI Simulation (LAB-SW1 / LAB-SW2)",
                "execution": "ACTIVE IN DEMO",
                "owner": "grounded_tutor",
                "when_chosen": "Trunk verification/native VLAN gap or hands-on readiness.",
                "selected": selected_id == "cli_sim",
            },
            {
                "modality_id": "pdf_review",
                "title": "Grounded Reference PDF Excerpt (RAG Corpus)",
                "execution": "SIMULATED OFFER",
                "owner": "grounded_tutor",
                "when_chosen": "Foundational access-vs-trunk or 802.1Q tagging gap.",
                "selected": selected_id == "pdf_review",
            },
            {
                "modality_id": "video_reset",
                "title": "Short Concept Video Walkthrough (Low Cognitive Load)",
                "execution": "SIMULATED OFFER",
                "owner": "personal_coach",
                "when_chosen": "Focus dimming signal (2 consecutive misses) — gentle visual pivot.",
                "selected": selected_id == "video_reset",
            },
            {
                "modality_id": "cml_base_lab",
                "title": "CML Base Lab — Clean-Slate Trunk Configuration",
                "execution": "PLANNED (P01 CML-MCP)",
                "owner": "grounded_tutor",
                "when_chosen": "High conceptual accuracy (>=80%) ready for full topology build.",
                "selected": selected_id == "cml_base_lab",
            },
            {
                "modality_id": "cml_fault_hunt",
                "title": "CML Lab — Fault Injection Hunt",
                "execution": "PLANNED (P01 CML-MCP)",
                "owner": "grounded_tutor",
                "when_chosen": "Clean-room CLI passed (exact SHA-256) + strong transfer aptitude.",
                "selected": selected_id == "cml_fault_hunt",
            },
            {
                "modality_id": "no_judgment_hold",
                "title": "Zero-Judgment Pause / Micro-Break",
                "execution": "ACTIVE IN DEMO",
                "owner": "personal_coach",
                "when_chosen": "Cognitive dimming (>=3 misses) or learner-requested breather.",
                "selected": selected_id == "no_judgment_hold",
            },
        ]

        result: dict[str, Any] = {
            "learner_profile": {
                "prior_knowledge": prior_knowledge,
                "baseline_accuracy_pct": accuracy_pct,
                "modality_affinity": modality_affinity,
                "facet_aptitude": facet_levels,
                "active_misconceptions": misconceptions,
                "security_flags": inj_flags,
                "lab_commands_run": lab_cmds,
            },
            "cognitive_function": {
                "state": cog_state,
                "label": cog_label,
                "consecutive_misses": self.consecutive_misses,
                "pace_state": self.pace_state,
                "neurodiversity_policy": (
                    "ADHD & neurodiversity-aware pacing: when cognitive function dims, "
                    "pause or switch modality immediately with zero judgment."
                ),
            },
            "tutor_decision": {
                "selected_modality_id": selected_id,
                "intervention_owner": owner,
                "rag_access": "shared_approved_rag_corpus (tutor + personal_coach)",
                "rationale": rationale,
                "candidates": candidates,
            },
        }
        if include_timeline:
            result["profile_timeline"] = list(self.profile_timeline)
        return result

    def to_dict(self, catalog: DemoCatalog) -> dict[str, Any]:
        return {
            "session_tag": self.session_id[:8],
            "active_profile": self.active_profile,
            "profile_description": self.profile_description,
            "pace_state": self.pace_state,
            "progress": self.compute_progress(catalog),
            "item_results": dict(self.item_results),
            "build_week_results": dict(self.build_week_results),
            "lab": self.lab.to_dict(),
            "last_router_decision": self.last_router_decision,
            "orchestrator": self.compute_orchestrator_state(catalog),
            "event_log": list(self.event_log[-25:]),
        }


class EphemeralSessionStore:
    """Thread-safe bounded LRU/TTL in-memory store isolating each visitor's session."""

    def __init__(self, *, max_sessions: int = 256, ttl_seconds: int = 3600) -> None:
        self._max_sessions = max_sessions
        self._ttl_seconds = ttl_seconds
        self._lock = threading.RLock()
        self._sessions: OrderedDict[str, VisitorSession] = OrderedDict()

    def _evict_expired(self, now: float) -> None:
        expired = [
            sid
            for sid, sess in self._sessions.items()
            if (now - sess.last_accessed) > self._ttl_seconds
        ]
        for sid in expired:
            self._sessions.pop(sid, None)

    def get_or_create(self, session_id: str | None) -> tuple[VisitorSession, bool]:
        now = time.monotonic()
        with self._lock:
            self._evict_expired(now)
            if session_id and session_id in self._sessions:
                sess = self._sessions[session_id]
                sess.last_accessed = now
                self._sessions.move_to_end(session_id)
                return sess, False

            new_id = secrets.token_urlsafe(32)
            sess = VisitorSession(session_id=new_id, created_at=now, last_accessed=now)
            sess.add_event(
                "system",
                "Initialized isolated ephemeral demo session (Tier 0 deterministic offline).",
            )
            self._sessions[new_id] = sess
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
            return sess, True

    def reset(self, session_id: str) -> VisitorSession:
        now = time.monotonic()
        with self._lock:
            self._evict_expired(now)
            self._sessions.pop(session_id, None)
            new_id = secrets.token_urlsafe(32)
            sess = VisitorSession(session_id=new_id, created_at=now, last_accessed=now)
            sess.add_event("system", "Session wiped and reset to clean baseline.")
            self._sessions[new_id] = sess
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
            return sess

    def active_count(self) -> int:
        with self._lock:
            self._evict_expired(time.monotonic())
            return len(self._sessions)

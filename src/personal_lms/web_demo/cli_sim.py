"""Clean-room deterministic switch CLI simulator for CCNA Objective 2.2 trunk repair.

Implements the exact ``trunk-cli-v1`` grammar, forbidden-token security boundary,
pre/post both-ends verification policy, and canonical SHA-256 state hashing
specified in ``packs/objective_2_2/scenario-trunk-native-vlan-mismatch.yaml``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any

STARTING_STATE_SHA256 = "1a690fc8dd23e944db746347732a5e3b063baad7dac05290e964946c90e93f90"
TARGET_REPAIRED_STATE_SHA256 = "6a7d2785a9765a2e953ff6f64925bf4d3084cfe3475b35b3608d9f86ae820b38"

_FORBIDDEN_SUBSTRINGS: tuple[str, ...] = ("|", ">", "<", ";", "&&", "$(", "`", "../", "~/", "sh ")
_RESERVED_ALLOWED_TOKENS: frozenset[str] = frozenset({"add", "remove", "except", "none"})


def _default_devices() -> dict[str, Any]:
    return {
        "lab-sw1": {
            "vlans": [10, 20, 99],
            "interfaces": {
                "gi0/1": {
                    "admin_up": True,
                    "oper_up": True,
                    "switchport_mode": "trunk",
                    "tagging": "dot1q",
                    "native_vlan": 99,
                    "allowed_vlans": [10, 20, 99],
                }
            },
        },
        "lab-sw2": {
            "vlans": [10, 20, 99],
            "interfaces": {
                "gi0/1": {
                    "admin_up": True,
                    "oper_up": True,
                    "switchport_mode": "trunk",
                    "tagging": "dot1q",
                    "native_vlan": 1,
                    "allowed_vlans": [10, 99],
                }
            },
        },
    }


def _parse_vlan_list(raw: str) -> list[int] | None:
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts:
        return None
    if parts[0].lower() in _RESERVED_ALLOWED_TOKENS:
        return None
    vlans: set[int] = set()
    for part in parts:
        if "-" in part:
            bounds = part.split("-", 1)
            if not (bounds[0].isdigit() and bounds[1].isdigit()):
                return None
            lo, hi = int(bounds[0]), int(bounds[1])
            if not (1 <= lo < hi <= 4094):
                return None
            vlans.update(range(lo, hi + 1))
        else:
            if not part.isdigit():
                return None
            vid = int(part)
            if not (1 <= vid <= 4094):
                return None
            vlans.add(vid)
    return sorted(vlans)


@dataclass
class TrunkLabSession:
    """Isolated per-visitor clean-room switch state machine."""

    current_device: str = "lab-sw2"
    command_mode: str = "operator"
    devices: dict[str, Any] = field(default_factory=_default_devices)
    history: list[dict[str, Any]] = field(default_factory=list)
    pre_observations: dict[str, set[str]] = field(
        default_factory=lambda: {"lab-sw1": set(), "lab-sw2": set()}
    )
    post_observations: dict[str, set[str]] = field(
        default_factory=lambda: {"lab-sw1": set(), "lab-sw2": set()}
    )
    mutated: bool = False
    mutation_count: int = 0
    diagnoses: set[str] = field(default_factory=set)
    rationale_codes: set[str] = field(default_factory=set)
    submitted_grade: dict[str, Any] | None = None

    def reset(self) -> None:
        self.current_device = "lab-sw2"
        self.command_mode = "operator"
        self.devices = _default_devices()
        self.history.clear()
        self.pre_observations = {"lab-sw1": set(), "lab-sw2": set()}
        self.post_observations = {"lab-sw1": set(), "lab-sw2": set()}
        self.mutated = False
        self.mutation_count = 0
        self.diagnoses.clear()
        self.rationale_codes.clear()
        self.submitted_grade = None

    def canonical_state_sha256(self) -> str:
        devices_payload: dict[str, Any] = {}
        for dev_id in sorted(self.devices):
            dev = self.devices[dev_id]
            ifaces_payload: dict[str, Any] = {}
            for iface_id in sorted(dev["interfaces"]):
                iface = dev["interfaces"][iface_id]
                ifaces_payload[iface_id] = {
                    "admin_up": bool(iface["admin_up"]),
                    "oper_up": bool(iface["oper_up"]),
                    "switchport_mode": str(iface["switchport_mode"]),
                    "tagging": str(iface["tagging"]),
                    "native_vlan": int(iface["native_vlan"]),
                    "allowed_vlans": sorted(int(v) for v in iface["allowed_vlans"]),
                }
            devices_payload[dev_id] = {
                "vlans": sorted(int(v) for v in dev["vlans"]),
                "interfaces": ifaces_payload,
            }
        canonical_payload = {
            "command_mode": self.command_mode,
            "current_device": self.current_device,
            "devices": devices_payload,
        }
        encoded = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        return hashlib.sha256(encoded).hexdigest()

    def prompt_label(self) -> str:
        host = self.current_device.upper()
        if self.command_mode == "operator":
            return f"{host}>"
        if self.command_mode == "privileged":
            return f"{host}#"
        if self.command_mode == "configuration":
            return f"{host}(config)#"
        return f"{host}(config-if)#"

    def _record_obs(self, kind: str) -> None:
        bucket = self.post_observations if self.mutated else self.pre_observations
        bucket[self.current_device].add(kind)

    def _format_trunk_table(self) -> str:
        iface = self.devices[self.current_device]["interfaces"]["gi0/1"]
        allowed = ",".join(str(v) for v in sorted(iface["allowed_vlans"]))
        return (
            f"Device: {self.current_device.upper()}\n"
            "Port      Mode         Encapsulation  Status        Native vlan\n"
            f"Gi0/1     {iface['switchport_mode']:<12} 802.1q         trunking      "
            f"{iface['native_vlan']}\n\n"
            "Port      Vlans allowed on trunk\n"
            f"Gi0/1     {allowed}"
        )

    def _format_switchport(self) -> str:
        iface = self.devices[self.current_device]["interfaces"]["gi0/1"]
        allowed = ",".join(str(v) for v in sorted(iface["allowed_vlans"]))
        return (
            f"Name: Gi0/1 ({self.current_device.upper()})\n"
            "Switchport: Enabled\n"
            f"Administrative Mode: {iface['switchport_mode']}\n"
            f"Operational Mode: {iface['switchport_mode']}\n"
            "Administrative Trunking Encapsulation: dot1q\n"
            f"Trunking Native Mode VLAN: {iface['native_vlan']}\n"
            f"Trunking VLANs Enabled: {allowed}"
        )

    def _format_vlan_brief(self) -> str:
        vlans = sorted(self.devices[self.current_device]["vlans"])
        names = {1: "default", 10: "USERS", 20: "DATA_VLAN20", 99: "MGMT_NATIVE"}
        lines = [
            "VLAN Name                             Status    Ports",
            "---- -------------------------------- --------- -----",
        ]
        for vid in [1, *vlans]:
            lines.append(f"{vid:<4} {names.get(vid, f'VLAN{vid}'):<32} active")
        return "\n".join(lines)

    def _grade_submission(self) -> dict[str, Any]:
        sw1 = self.devices["lab-sw1"]["interfaces"]["gi0/1"]
        sw2 = self.devices["lab-sw2"]["interfaces"]["gi0/1"]
        invariants_ok = (
            sw1["native_vlan"] == 99
            and sw2["native_vlan"] == 99
            and set(sw1["allowed_vlans"]) >= {10, 20, 99}
            and set(sw2["allowed_vlans"]) >= {10, 20, 99}
            and self.canonical_state_sha256() == TARGET_REPAIRED_STATE_SHA256
        )
        final_state_pts = 45 if invariants_ok else 0

        pre_both = {"trunk", "switchport"}.issubset(self.pre_observations["lab-sw1"]) and {
            "trunk",
            "switchport",
        }.issubset(self.pre_observations["lab-sw2"])
        post_sw2 = {"trunk", "switchport"}.issubset(self.post_observations["lab-sw2"])
        verification_pts = (15 if pre_both else 0) + (10 if post_sw2 else 0)

        diag_ok = {"native-vlan-mismatch", "allowed-vlan-omission"}.issubset(self.diagnoses)
        localization_pts = 15 if diag_ok else (8 if self.diagnoses else 0)
        minimality_pts = (
            10 if (invariants_ok and self.mutation_count <= 3) else (5 if invariants_ok else 0)
        )
        rationale_ok = {"endpoint-agreement", "allowed-set-end-to-end"}.issubset(
            self.rationale_codes
        )
        rationale_pts = 5 if rationale_ok else (2 if self.rationale_codes else 0)

        total = (
            final_state_pts + verification_pts + localization_pts + minimality_pts + rationale_pts
        )
        return {
            "total": total,
            "passed": total >= 85 and invariants_ok,
            "final_state": final_state_pts,
            "verification": verification_pts,
            "localization_repair": localization_pts,
            "minimality": minimality_pts,
            "rationale": rationale_pts,
            "invariants_ok": invariants_ok,
            "pre_both_ends_verified": pre_both,
            "post_repair_verified": post_sw2,
            "state_sha256": self.canonical_state_sha256(),
            "target_sha256": TARGET_REPAIRED_STATE_SHA256,
        }

    def execute(self, raw_command: str) -> dict[str, Any]:
        """Execute one clean-room command and return structured terminal + state output."""
        cmd = " ".join(raw_command.strip().split())
        prompt_before = self.prompt_label()
        if not cmd:
            return self._record_entry(prompt_before, "", "Enter a command or type 'help'.", "info")

        lower = cmd.lower()
        for bad in _FORBIDDEN_SUBSTRINGS:
            if bad in lower:
                return self._record_entry(
                    prompt_before,
                    cmd,
                    "POLICY DENIED: Shell escapes, pipes, redirects, and path traversal are "
                    "explicitly forbidden in trunk-cli-v1 clean-room mode.",
                    "denied",
                )

        if lower == "help":
            help_text = (
                "Allowed trunk-cli-v1 commands:\n"
                "  operator:      enable | help | exit\n"
                "  privileged:    connect lab-sw1 | connect lab-sw2 | configure terminal\n"
                "                 show interfaces trunk | show interface gi0/1 switchport\n"
                "                 show vlan brief | submit solution\n"
                "                 diagnose native-vlan-mismatch device=lab-sw2 "
                "interface=gi0/1 expected=99\n"
                "                 diagnose allowed-vlan-omission device=lab-sw2 "
                "interface=gi0/1 vlan=20\n"
                "                 submit rationale endpoint-agreement,allowed-set-end-to-end\n"
                "  configuration: interface gi0/1 | end | exit\n"
                "  interface:     switchport mode trunk | switchport trunk native vlan <id>\n"
                "                 switchport trunk allowed vlan add <list>\n"
                "                 switchport trunk allowed vlan <list>\n"
                "                 no switchport trunk native vlan | end | exit"
            )
            return self._record_entry(prompt_before, cmd, help_text, "ok")

        if lower == "exit":
            if self.command_mode == "interface":
                self.command_mode = "configuration"
            elif self.command_mode == "configuration":
                self.command_mode = "privileged"
            elif self.command_mode == "privileged":
                self.command_mode = "operator"
            return self._record_entry(prompt_before, cmd, f"Mode -> {self.command_mode}", "ok")

        if lower == "end" and self.command_mode in {"configuration", "interface"}:
            self.command_mode = "privileged"
            return self._record_entry(prompt_before, cmd, "Returned to privileged EXEC mode.", "ok")

        if lower == "enable":
            if self.command_mode != "operator":
                return self._record_entry(
                    prompt_before, cmd, "Already in privileged or config mode.", "info"
                )
            self.command_mode = "privileged"
            return self._record_entry(prompt_before, cmd, "Entered privileged EXEC mode.", "ok")

        if self.command_mode == "privileged":
            if lower in {"connect lab-sw1", "connect lab-sw2"}:
                self.current_device = lower.split()[1]
                return self._record_entry(
                    prompt_before, cmd, f"Connected to {self.current_device.upper()}.", "ok"
                )
            if lower in {"configure terminal", "conf t"}:
                self.command_mode = "configuration"
                return self._record_entry(
                    prompt_before,
                    cmd,
                    "Enter configuration commands, one per line. End with 'end'.",
                    "ok",
                )
            if lower in {"show interfaces trunk", "show int trunk"}:
                self._record_obs("trunk")
                return self._record_entry(prompt_before, cmd, self._format_trunk_table(), "ok")
            if lower in {"show interface gi0/1 switchport", "show int gi0/1 switchport"}:
                self._record_obs("switchport")
                return self._record_entry(prompt_before, cmd, self._format_switchport(), "ok")
            if lower == "show vlan brief":
                self._record_obs("vlan")
                return self._record_entry(prompt_before, cmd, self._format_vlan_brief(), "ok")
            if re.fullmatch(
                r"diagnose native-vlan-mismatch device=lab-sw2 interface=gi0/1 expected=99", lower
            ):
                self.diagnoses.add("native-vlan-mismatch")
                return self._record_entry(
                    prompt_before,
                    cmd,
                    "Recorded fault finding: native-vlan-mismatch (lab-sw2 gi0/1).",
                    "ok",
                )
            if re.fullmatch(
                r"diagnose allowed-vlan-omission device=lab-sw2 interface=gi0/1 vlan=20", lower
            ):
                self.diagnoses.add("allowed-vlan-omission")
                return self._record_entry(
                    prompt_before,
                    cmd,
                    "Recorded fault finding: allowed-vlan-omission (lab-sw2 gi0/1 vlan 20).",
                    "ok",
                )
            if lower.startswith("submit rationale "):
                codes = {
                    c.strip()[:64]
                    for c in lower.removeprefix("submit rationale ").split(",")
                    if c.strip()
                }
                for code in sorted(codes):
                    if len(self.rationale_codes) < 12:
                        self.rationale_codes.add(code)
                return self._record_entry(
                    prompt_before,
                    cmd,
                    f"Recorded rationale codes: {', '.join(sorted(self.rationale_codes))}.",
                    "ok",
                )
            if lower == "submit solution":
                grade = self._grade_submission()
                self.submitted_grade = grade
                status_word = "PASSED" if grade["passed"] else "INCOMPLETE"
                msg = (
                    f"Lab Evaluation: {status_word} ({grade['total']}/100)\n"
                    f"  Final State: {grade['final_state']}/45 | "
                    f"Verification: {grade['verification']}/25\n"
                    f"  Diagnosis: {grade['localization_repair']}/15 | "
                    f"Minimality: {grade['minimality']}/10 | "
                    f"Rationale: {grade['rationale']}/5\n"
                    f"  Canonical SHA-256: {grade['state_sha256']}"
                )
                return self._record_entry(
                    prompt_before, cmd, msg, "ok" if grade["passed"] else "warn"
                )

        if self.command_mode == "configuration" and lower in {"interface gi0/1", "int gi0/1"}:
            self.command_mode = "interface"
            return self._record_entry(
                prompt_before, cmd, "Entered interface Gi0/1 config mode.", "ok"
            )

        if self.command_mode == "interface":
            iface = self.devices[self.current_device]["interfaces"]["gi0/1"]
            if lower == "switchport mode trunk":
                iface["switchport_mode"] = "trunk"
                self.mutated = True
                self.mutation_count += 1
                return self._record_entry(prompt_before, cmd, "Gi0/1 set to trunk mode.", "ok")
            if lower == "no switchport trunk native vlan":
                iface["native_vlan"] = 1
                self.mutated = True
                self.mutation_count += 1
                return self._record_entry(
                    prompt_before, cmd, "Gi0/1 native VLAN restored to 1.", "ok"
                )
            m_native = re.fullmatch(r"switchport trunk native vlan (\d+)", lower)
            if m_native:
                vid = int(m_native.group(1))
                if not 1 <= vid <= 4094:
                    return self._record_entry(
                        prompt_before, cmd, "Invalid VLAN ID (1..4094).", "error"
                    )
                iface["native_vlan"] = vid
                self.mutated = True
                self.mutation_count += 1
                return self._record_entry(
                    prompt_before,
                    cmd,
                    f"{self.current_device.upper()} Gi0/1 native VLAN -> {vid}.",
                    "ok",
                )
            m_add = re.fullmatch(r"switchport trunk allowed vlan add (.+)", lower)
            if m_add:
                parsed = _parse_vlan_list(m_add.group(1))
                if parsed is None:
                    return self._record_entry(
                        prompt_before, cmd, "Invalid VLAN list operand.", "error"
                    )
                iface["allowed_vlans"] = sorted(set(iface["allowed_vlans"]).union(parsed))
                self.mutated = True
                self.mutation_count += 1
                vlans = iface["allowed_vlans"]
                return self._record_entry(
                    prompt_before,
                    cmd,
                    f"{self.current_device.upper()} Gi0/1 allowed VLANs -> {vlans}.",
                    "ok",
                )
            m_rep = re.fullmatch(r"switchport trunk allowed vlan (.+)", lower)
            if m_rep:
                parsed = _parse_vlan_list(m_rep.group(1))
                if parsed is None:
                    return self._record_entry(
                        prompt_before,
                        cmd,
                        "Invalid VLAN list (reserved tokens like add/remove require "
                        "their subcommand form).",
                        "error",
                    )
                iface["allowed_vlans"] = parsed
                self.mutated = True
                self.mutation_count += 1
                vlans = iface["allowed_vlans"]
                return self._record_entry(
                    prompt_before,
                    cmd,
                    f"{self.current_device.upper()} Gi0/1 allowed VLANs -> {vlans}.",
                    "ok",
                )

        return self._record_entry(
            prompt_before,
            cmd,
            f"Unrecognized or invalid command in '{self.command_mode}' mode. Type 'help'.",
            "error",
        )

    def _record_entry(self, prompt: str, command: str, output: str, status: str) -> dict[str, Any]:
        entry = {"prompt": prompt, "command": command, "output": output, "status": status}
        self.history.append(entry)
        if len(self.history) > 80:
            del self.history[:-80]
        return entry

    def to_dict(self) -> dict[str, Any]:
        sha = self.canonical_state_sha256()
        return {
            "current_device": self.current_device,
            "command_mode": self.command_mode,
            "prompt": self.prompt_label(),
            "devices": copy.deepcopy(self.devices),
            "state_sha256": sha,
            "starting_sha256": STARTING_STATE_SHA256,
            "target_sha256": TARGET_REPAIRED_STATE_SHA256,
            "matches_target_hash": sha == TARGET_REPAIRED_STATE_SHA256,
            "pre_observations": {k: sorted(v) for k, v in self.pre_observations.items()},
            "post_observations": {k: sorted(v) for k, v in self.post_observations.items()},
            "diagnoses": sorted(self.diagnoses),
            "rationale_codes": sorted(self.rationale_codes),
            "submitted_grade": self.submitted_grade,
            "history": list(self.history),
        }

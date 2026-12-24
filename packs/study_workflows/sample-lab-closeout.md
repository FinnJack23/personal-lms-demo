# Sample Lab Closeout

This is a redacted example. Replace sample values with lab-approved values and keep private course files, credentials, and screenshots out of GitHub.

## Lab Name
Redacted VLAN Connectivity Lab

## Course / Module
- Course: NETXXX
- Module: Module XX
- Activity name: Redacted Packet Tracer activity
- Completion date: YYYY-MM-DD

## Source Files Used
- Packet Tracer activity file: `[REDACTED].pka`
- Instructions PDF or worksheet: `[REDACTED]`
- Supporting notes: `obsidian/packet-tracer-note-template.md`
- Redaction status: Private names, credentials, and screenshots removed.

## Objective
Configure VLANs, access ports, trunking, and basic connectivity between sample hosts.

## Final Score
- Packet Tracer completion percentage: 100 percent
- Required checks passed: VLAN creation, port assignment, trunk status, host connectivity
- Remaining blockers: None

## Topology Summary
- Devices: 2 switches, 1 router, 2 sample hosts
- Links: Access links to hosts and one trunk link between switches
- Network segments: Redacted student LAN and redacted staff LAN
- Services: HTTP test server on a documentation-only sample address

## Addressing Table
| Device | Interface | IP Address | Subnet Mask / Prefix | Default Gateway | Notes |
| --- | --- | --- | --- | --- | --- |
| PC-A | NIC | `192.0.2.10` | `/24` | `192.0.2.1` | Redacted sample host |
| PC-B | NIC | `192.0.2.20` | `/24` | `192.0.2.1` | Redacted sample host |

## VLAN / Interface Table
| Device | Interface | VLAN | Mode | Description | Status |
| --- | --- | --- | --- | --- | --- |
| SW1 | Fa0/1 | 10 | access | Sample user port | up |
| SW1 | Fa0/24 | trunk | trunk | Link to SW2 | up |

## Device Configuration Summary
| Device | Role | Key Configuration | Verification |
| --- | --- | --- | --- |
| SW1 | Access switch | VLAN 10, access port, trunk port | `show vlan brief`, `show interfaces trunk` |
| SW2 | Access switch | Matching VLAN and trunk settings | `show vlan brief`, `show interfaces trunk` |

## Paste-Ready Command Blocks
### Device: SW1
```text
configure terminal
vlan 10
name REDACTED_USERS
interface fa0/1
switchport mode access
switchport access vlan 10
interface fa0/24
switchport mode trunk
end
write memory
```

## Verification Commands
```text
show vlan brief
show interfaces trunk
show ip interface brief
ping 192.0.2.20
```

## Expected Output Clues
- VLAN 10 appears in `show vlan brief`.
- Fa0/1 appears as an access port in VLAN 10.
- Fa0/24 appears as trunking.
- Ping to `192.0.2.20` succeeds in the sample topology.

## Browser / Server Tests
| Test | Paste-Ready IP Or URL | Expected Result |
| --- | --- | --- |
| Web | `http://192.0.2.50` | Sample page loads |

## Issues Encountered
- Symptom: Host-to-host ping failed.
- Affected device or service: SW1 access port.
- Error message or failed check: VLAN mismatch in `show vlan brief`.

## Root Cause
The access port was assigned to the wrong VLAN.

## Fix Applied
```text
configure terminal
interface fa0/1
switchport access vlan 10
end
```

## Outcome
The lab reached the target score after correcting the access VLAN.

## What The Lab Taught
- Concept: VLAN membership must match the intended host segment.
- Why it matters: Incorrect VLAN assignment breaks Layer 2 reachability.
- How to recognize it again: Check `show vlan brief` before chasing routing issues.

## Key Commands
- `show vlan brief`
- `show interfaces trunk`
- `switchport access vlan <vlan-id>`

## Troubleshooting Patterns
- Pattern: Ping fails even when IP settings look correct.
- Verification command: `show vlan brief`
- Fix strategy: Confirm the access port belongs to the expected VLAN.

## CCNA Objective Mapping
- Objective: Redacted switching objective.
- Evidence from this lab: VLAN creation, access-port assignment, trunk verification.

## Next Steps
Review inter-VLAN routing and add a redacted diagram.

## Stretch Goals
1. Add inter-VLAN routing.
2. Add DHCP for the sample VLAN.
3. Add a public-safe portfolio summary.

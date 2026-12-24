# Sample Question Bank Entry

This is a redacted example. Do not paste private screenshots, restricted question content, grades, or answer keys into GitHub.

## Topic
Switching fundamentals

## Module / Course
- Course: NETXXX
- Module: Module XX
- Certification objective: Redacted CCNA switching objective

## Source Screenshots / Files
- Screenshot or file name: `[REDACTED-SCREENSHOT].png`
- Source date: YYYY-MM-DD
- Redaction status: Screenshot not committed; text summarized from a public-safe training prompt.

## Question Number
Sample-001

## Question Text
A host cannot reach another host on the same sample VLAN. Which command should be checked first to confirm access-port VLAN membership?

## Exhibit Details
- Devices: SW1, PC-A, PC-B
- Interfaces: Fa0/1, Fa0/2
- IPs/subnets: `192.0.2.0/24` sample network
- Routing protocols/process IDs: None shown
- Timers/priorities/router IDs: None shown
- CLI command shown: Redacted
- Key output lines: Redacted

## Answer Choices
| Choice | Text | Review Notes |
| --- | --- | --- |
| A | `show vlan brief` | Checks VLAN membership. |
| B | `show ip route` | Routing table is not the first Layer 2 check. |
| C | `show version` | Device version does not verify VLAN membership. |
| D | `show clock` | Time settings do not verify VLAN membership. |

## Correct Answer
**Answer: A**

## Why The Correct Answer Is Correct
`show vlan brief` shows which access ports belong to each VLAN, which directly tests the suspected Layer 2 issue.

## Why Wrong Answers Are Traps
| Choice | Trap Logic |
| --- | --- |
| B | Looks useful for connectivity, but same-VLAN failures should start with Layer 2 membership. |
| C | Gives platform information, not forwarding or VLAN state. |
| D | Can matter for logs, but not for access-port membership. |

## Memory Cue
Same VLAN problem means check VLAN membership before routing.

## Related Commands
```text
show vlan brief
show interfaces status
show running-config | section interface
```

## CCNA Objective Mapping
- Objective: Redacted switching objective.
- Confidence: Medium until matched against official objectives.
- Evidence: The question tests VLAN membership verification.

## Notes
Keep the original screenshot in private storage only.

## Final Review Checklist
- [x] Question text summarized accurately.
- [x] All visible choices captured.
- [x] Correct answer bolded or clearly marked.
- [x] Wrong-answer traps explained.
- [x] Exhibit details captured.
- [x] Related commands listed.
- [x] CCNA objective mapped only if verified.
- [x] Private screenshot content removed before publishing.

---
name: find-recurring
description: How to read find_recurring's answer — which groups are recurring problems, which are alert noise, and how a fleet reads.
---
# Reading find_recurring

`find_recurring` returns two lists, `subjects` and `fleets`. Each holds `groups`, most active first:

- `group_id` — the problem's id. The same workload, resource or fleet gets the same id every run. It
  is the plan key and the `problem_id` on the ticket. Never make up your own.
- `key` — subjects: `[namespace, workload or resource]` (for cloud resources the namespace is the
  service, e.g. `AmazonECS`). Fleets: `[metric]`, e.g. `WindowsCPUUtilization`.
- `buckets` — events per week, oldest first (4 numbers). `buckets_active` — weeks with an event.
- `events`, `first_seen`, `last_seen`, `priorities`, `alertnames` (up to 10) + `alertname_count`.
- `members` (up to 20) + `member_count` — the pods' or instances' names behind the group.
- `newest_event_id` — read this event when you need evidence.
- `analysis` — a pointer to the newest completed investigation written in the 4 weeks:
  `event_id`, `analysed_at`. No text: `read_analysis` with that `event_id` reads the report.
  `null` when there is none; `read_analysis` on `newest_event_id` may still find an older report or
  an incident, else you work the cause out yourself.

Every group already fired in at least `min_weeks` of the 4 weeks, `min_events` times, with at least
one HIGH, CRITICAL or P0–P2 event. Heartbeats and autoscaling alarms are already left out.

## Problem or alert noise
A group is a **problem** when something is actually wrong and stays wrong or keeps breaking:
crash loops, OOM kills, failing tasks or jobs, 5xx from a service, a disk or memory filling, a
resource unreachable, a dependency failing. It gets a ticket.

It is **alert noise** — say so on the page in one line, and don't ask for a ticket — when:
- the alert measures volume, not failure: request counts, allowed requests, traffic, throughput;
- the investigation says it is expected behaviour: planned maintenance or patching windows,
  scheduled reboots, a backup or scan job's known load, a test or synthetic check;
- the investigation says the alert itself is wrong: a false positive, a scrape target that does not
  exist on this platform (for example control-plane targets on a managed cluster), a threshold below
  normal load. That is a tuning problem for whoever owns the alert, not this agent's ticket.

When unsure, it is a problem: a person reviews every ask. Judge noise only from what you read: the
alert names, and for the problems you ask about, the report. Never read reports just to sort noise.

## Fleets
A fleet is one metric's alarms on many instances. It is one problem, not one per instance: the
ticket lists the instances (`members`, `member_count`) and says the cause they share. The fleet's
`analysis` points at one instance's report: read it, say whether it names something every host
shares (a schedule, an agent, a setting), and write "cause read on 1 instance". Don't claim the whole fleet shares it without reading. A fleet of
reboot alarms during patching windows is alert noise.

## Same problem, two groups
A workload in `subjects` and an instance fleet that is its nodes can describe one incident. Ask for
each only once: the one with the clearer cause, and name the other in its body.

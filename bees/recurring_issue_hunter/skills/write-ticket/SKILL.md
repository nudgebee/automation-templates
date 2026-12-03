---
name: write-ticket
description: The title, body and weekly comment of a recurring-problem ticket.
---
# Writing the ticket

**Title:** `Recurring: <account name> · <subject or fleet: metric> · <main alert>` — the main alert is
the first of `alertnames`. At most 120 characters. The account name is in `nudgebee_accounts_list`.

**Body** (Markdown, in this order, under 6,000 characters):

```
## What keeps happening
<subject> fired <events> times in the last 4 weeks, in <buckets_active> of 4 weeks (per week, oldest
first: <b1>, <b2>, <b3>, <b4>). First seen <first_seen>, last seen <last_seen>.
Alerts: <alertnames, comma-separated> (+<n> more when alertname_count is larger).
<For a fleet: Instances (<member_count>): <members>.>
Newest event: <newest_event_id>.

## Why
<The cause in 1–3 sentences: the incident's cause, else the report's root cause, else the RCA, else
your own reads.>
Source: <"incident <id>", "investigation of event <event_id>, <analysed_at>" or "read this run: <the reads>">.
Evidence:
- <one line per fact, each with where it came from>

## Proposed fix
<One concrete change, from the report's next steps or the remediation summary when they name one:
the exact setting, limit, schedule, file or command, with the value to set.
If the cause is in code and a repository is known, name the file or service. Say what it changes.>

## How to confirm it is fixed
<What stops: e.g. "no <alert> on <subject> for 2 weeks", or the query or check that showed the cause.>

<For a problem that came back: Came back after <old ticket URL> was closed on <date>.>

---
Opened by the Recurring Issue Hunter after a person approved it.
problem_id: <group_id>
```

The `problem_id:` line is how the next run finds this ticket. Keep it the last line, exactly as shown.

Never put secrets, tokens or full log dumps in a ticket: quote at most 3 log lines, trimmed.

**Weekly comment** (`update_issue`), only when the counts changed:

```
<date>: still recurring. Last 4 weeks per week, oldest first: <b1>, <b2>, <b3>, <b4> (<events> events),
last seen <last_seen>.<If the cause changed: New cause: <one sentence>.>
```

When it stopped: `<date>: stopped recurring since <last_seen>. Leaving this open for its owner to close.`

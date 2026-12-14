---
name: write-up
description: A recurring problem's finding and note (they become the ticket a person opens from the page), and the weekly ticket comment.
---
# Writing a problem up

A person opens the ticket from the finding with Create ticket. The ticket is built from what you
write: the finding's `title` (with its target and subject) is the ticket's subject, the finding's
`detail` and the note's `detail` go under "What's wrong", the note's `fix` under "What to do", and
the note's `links` under "Links". Write each for an engineer who has never seen this task agent.
Never write about this run's own state ("pending approval", "will retry") in them.

**Finding `title`:** what keeps happening, in one line, e.g. `OOMKilled every week` or
`Deadlocks between orders transactions`. Under 80 characters.

**Finding `detail`** (the counts line):
```
Fired <events> times in the last 4 weeks, in <buckets_active> of 4 weeks (per week, oldest first:
<b1>, <b2>, <b3>, <b4>). First seen <first_seen>, last seen <last_seen>.<For a fleet: Instances
(<member_count>): <members>.> Newest event: <newest_event_id>.
```

**Note `detail`** (Markdown, under 3,000 characters):
```
**Why:** <The cause in 1–3 sentences: the incident's cause, else the report's root cause, else the
RCA, else your own reads.>
Source: <"incident <id>", "investigation of event <event_id>, <analysed_at>" or "read this run: <the reads>">.

**Evidence:**
- <one line per fact, each with where it came from>

<For a problem that came back: Came back after <old ticket URL> was closed on <date>.>
<Other alerts or groups with the same cause, when you know them: Same cause: <subject · alert>.>

problem_id: <group_id>
```
The `problem_id:` line is how the next run finds the ticket made from this note. Keep it the last
line, exactly as shown.

With no cause found: `**Why:** not found yet.`, then what you read and what is still unknown, and
the `problem_id:` line. No `fix`.

**Note `fix`** (under 1,500 characters):
```
<One concrete change, from the report's next steps or the remediation summary when they name one:
the exact setting, limit, schedule, file or command, with the value to set. If the cause is in
code and a repository is known, name the file or service. Say what it changes.>

**How to confirm it is fixed:** <what stops, e.g. "no <alert> on <target> for 2 weeks", or the
query or check that showed the cause.>
```
For alert noise: the fix is to the alert (threshold, evaluation window, or remove it), and say why
it is noise.

**Note `links`:** the investigation or incident the cause came from, as `title: url` strings, when
the analysis gave one. Nothing else.

Never put secrets, tokens or full log dumps in a note: quote at most 3 log lines, trimmed.

**Weekly comment** (`update_issue`), only when the counts changed:
```
<date>: still recurring. Last 4 weeks per week, oldest first: <b1>, <b2>, <b3>, <b4> (<events> events),
last seen <last_seen>.<If the cause changed: New cause: <one sentence>.>
```

When it stopped: `<date>: stopped recurring since <last_seen>. Leaving this open for its owner to close.`

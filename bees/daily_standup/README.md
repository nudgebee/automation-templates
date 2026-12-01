# Daily Standup

Runs the team's standup in a Slack thread, so nobody has to type it from scratch.

Every working evening (19:00 IST, Monday to Friday) the task agent:

1. **Closes today.** It reads today's standup thread, applies each person's replies (a corrected plan,
   or a line starting with `blocker:`), works out what they did today from GitHub, and posts a
   `Standup summary` reply in the thread.
2. **Drafts the next working day.** It posts a new thread with one reply per person: *Done today*
   (merged and in-progress pull requests, reviews), *Plan* (open pull requests and assigned issues)
   and *Stuck* (a pull request waiting for review, failing checks, an assigned issue with no update).
   People correct it by replying in the thread before the next evening.
3. **On Fridays, sums up the week:** 3 to 5 lines per person, posted to the channel.

Every entry is kept on the task agent's **Daily standup** dashboard: done, plan and blockers per person
and day, weekly summaries, and per-person numbers (replied, pull requests merged, reviews given).

## Setup
- **Team**: `github_login:slack_member_id` per person, comma-separated.
- **Standup channel**: the Slack channel. The Nudgebee Slack app must be in it.
- **Repositories or organizations**: where activity counts.
- A GitHub integration that can read those repositories.

## Limits
- A person corrects their plan and blockers. *Done* for a day is final once that evening's run has
  closed it: GitHub activity plus anything their reply in that day's thread added.
- Replies go in the channel thread, not in a direct message to the Slack app.
- One time zone (IST) and one schedule for the whole team. There are no holidays: pause the task
  agent on a team holiday.

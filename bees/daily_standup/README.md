# Daily Standup

Runs the team's standup in a Slack thread, like an async standup bot.

Every working evening (19:00 IST, Monday to Friday) the task agent:

1. **Closes today.** It reads today's standup thread, posts a `Standup summary` reply (one line per
   person, and who didn't reply), and keeps each person's update: what they got done, what they are
   working on, and their blockers. A blocker stays open until the person says it is resolved.
2. **Posts the next working day's questions** in a new thread, mentioning everyone on the team:
   what did you get done, what are you working on, anything blocking you. People reply in the thread
   any time before 19:00 that day.
3. **On Fridays, sums up the week:** 2 to 3 lines per person, posted to the channel.

Every update is kept on the task agent's **Daily standup** dashboard: done and plan per person and
day, open blockers, who replied each week, and weekly summaries.

## Setup
- **Team**: `name:slack_member_id` per person, comma-separated.
- **Standup channel**: the Slack channel. The Nudgebee Slack app must be in it.

## Limits
- Replies go in the channel thread, not in a direct message to the Slack app.
- A day's update is what the person wrote in that day's thread by 19:00; later replies count for the
  next day.
- One time zone (IST) and one schedule for the whole team. No reminders yet. There are no holidays:
  pause the task agent on a team holiday.

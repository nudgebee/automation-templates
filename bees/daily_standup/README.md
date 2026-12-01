# Daily Standup

Runs the team's standup in a Slack thread, like an async standup bot.

Every evening at 19:00 IST, on the team's working days, the task agent:

1. **Closes today.** It reads today's standup thread and posts a `Standup summary` reply: one line per
   person, who didn't reply, and who is out of office. It keeps each person's update (what they got
   done, what they're working on, blockers). A blocker stays open until the person says it's resolved.
   Replies that came in after yesterday's close are added to today's update, marked late.
2. **Posts the next working day's questions** in a new thread and mentions everyone who isn't out of
   office: what did you get done, what are you working on, anything blocking you.
3. **On the week's last working day, sums up the week:** 2 to 3 lines per person, and how many days
   each person replied.

**Out of office:** a person replies "ooo until <date>" in a standup thread, or an admin lists planned
leave in the **Out of office** setting. Out-of-office days are not counted as missed.

**Not replying:** after **Flag after missed days** working days in a row without a reply, the person is
flagged on the task agent's page and in the summary.

The **Daily standup** dashboard shows attendance per person and month (days asked, replied, out of
office), the people not replying, open blockers, every update by person and day, and weekly summaries.

## Setup
- **Team**: `name:slack_member_id` per person, comma-separated.
- **Standup channel**: the Slack channel. The Nudgebee Slack app must be in it.
- **Working days**: for example `mon,tue,wed,thu,fri,sat` for a six-day week.

## Limits
- Replies go in the channel thread, not in a direct message to the Slack app.
- One time zone (IST) and one time (19:00) for the whole team. No reminders yet.

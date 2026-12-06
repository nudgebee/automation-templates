# Daily Standup

Runs the team's standup over Slack direct messages, like an async standup bot.

On each working day:

1. **10:00 IST: asks.** Each person who isn't out of office gets the standup questions in a direct
   message from the Nudgebee app, one at a time: what did you get done, what are you working on,
   anything blocking you. Each next question arrives as soon as they answer the last. When they finish,
   their update is posted to the standup channel in one coloured block. Their answers get a ✅ instead of a Nubi reply;
   anything else they send the app still goes to Nubi. The first question waits until the 23:00
   deadline, the others 15 minutes each.
2. **23:45 IST: closes the day.** The task agent reads everyone's answers and records on its
   dashboard who replied, who didn't and who was out of office, and each person's update: what they got
   done, what they're working on, and their blockers. It posts nothing to Slack. A blocker stays open
   until the person says it's resolved.
3. **On the week's last working day, sums up the week** on the dashboard, once: for each person it reads
   every update of the week (not just the latest) and writes what they got done grouped by area, what is
   still in progress, open blockers, and how many of the days they were asked they replied.

**Out of office:** a person answers the first question with "ooo until <date>", or an admin lists planned leave in the **Out
of office** setting. Out-of-office days are not counted as missed, and the person isn't asked.

**Not replying:** after **Flag after missed days** working days in a row without a reply, the person is
flagged on the task agent's page.

**Not delivered:** if a person's question can't be sent (a wrong Slack member ID, say), that day isn't counted
as missed. They're listed with Slack's reason under **Questions not delivered** so an admin can fix the setting.

**Asking again:** run the task agent by hand and ask it to ask someone again ("ask alice again"). The 23:45
close reads every run of that day, so an answer to the second ask counts.

The **Daily standup** dashboard shows every update word for word (latest first), each person's attendance
(days asked, days replied, and days out of office), one row per person not replying, questions not
delivered, open blockers, and weekly summaries. Updates and warnings show only on the day whose close
recorded them, never again on a day off or the next morning; open blockers show every day until resolved. Long updates in the channel fold behind "Show more".

## Setup
- **Team**: `name:slack_member_id` per person, comma-separated.
- **Standup channel**: where the summaries go. The Nudgebee Slack app must be in it.
- **Working days**: for example `mon,tue,wed,thu,fri,sat` for a six-day week.

## Limits
- One time zone (IST) and fixed times (10:00 ask, 23:00 deadline, 23:45 close) for the whole team. No reminders yet.
- A day's updates appear on the dashboard at the 23:45 close, not as people answer.
- Answers after the deadline (23:00, or 23:30 for the last two questions) are not collected for that day.

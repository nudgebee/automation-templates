# Daily Standup

Runs the team's standup over Slack direct messages, like an async standup bot.

On each working day:

1. **10:00 IST: asks.** Each person who isn't out of office gets the standup questions in a direct
   message from the Nudgebee app, one at a time: what did you get done, what are you working on,
   anything blocking you. Each next question arrives as soon as they answer the last. When they finish,
   their update is posted to the standup channel in one coloured block. Their answers get a ✅ instead of a Nubi reply;
   anything else they send the app still goes to Nubi. The first question waits six hours, the others 15
   minutes each.
2. **16:00 IST: one reminder.** Anyone who hasn't answered the first question gets one reminder in the
   same DM, which waits until the 23:00 deadline. If that goes unanswered too, they're told the standup has
   closed, so they don't answer into a DM that no longer records it. Someone who answered gets no reminder.
3. **16:30 IST: who has answered.** The task agent records, for the dashboard's **Today** view, who has
   answered, who was reminded and still hasn't, and who is out of office.
4. **23:45 IST: closes the day.** The task agent reads everyone's answers and records on its
   dashboard who replied, who didn't and who was out of office, and each person's update: what they got
   done, what they're working on, and their blockers. Each missed day is listed on its own, and each
   person's attendance for the month so far is counted. A blocker stays open until the person says it's
   resolved.
5. **On the week's last working day, sums up the week** on the dashboard and in the standup channel, once:
   for each person it reads every update of the week (not just the latest) and writes what they got done
   grouped by area, what is still in progress, open blockers, and how many of the days they were asked they
   replied. That one post is the only thing the task agent itself posts.

**Out of office:** a person answers the first question with "ooo until <date>", or an admin lists planned leave in the **Out
of office** setting. Out-of-office days are not counted as missed, and the person isn't asked.

**Not replying:** after **Flag after missed days** working days in a row without a reply, the person is
flagged on the task agent's page.

**Not delivered:** if a person's question can't be sent (a wrong Slack member ID, say), that day isn't counted
as missed. They're listed with Slack's reason under **Questions not delivered** so an admin can fix the setting.

**Asking again:** run the task agent by hand and ask it to ask someone again ("ask alice again"). The 23:45
close reads every run of that day, so an answer to the second ask counts.

**Who has answered:** run the task agent by hand during the day ("who has answered?") to bring the Today view
up to date before 16:30 or after.

The **Daily standup** dashboard has a **Person** picker at the top that every panel follows. It shows today's
answers so far (empty once the day has closed), every update word for word (latest first), weekly summaries,
each person's attendance for the month ("replied 7 of 8 working days in December (88%)", days out of office
and the days missed, as counted at each close), every missed day, one row per person not replying, questions
not delivered, and open blockers. Updates and warnings show only on the day whose close recorded them, never
again on a day off or the next morning; open blockers show every day until resolved. To see one day, set the
dashboard's time range to that day. Long updates in the channel fold behind "Show more".

Answers are stored as they were typed: Slack sends `&`, `<` and `>` as `&amp;`, `&lt;` and `&gt;`, and the
stored update reads them back. Updates stored before 0.9.0 keep the escaped text.

## Setup
- **Team**: `name:slack_member_id` per person, comma-separated.
- **Standup channel**: where the summaries go. The Nudgebee Slack app must be in it.
- **Working days**: for example `mon,tue,wed,thu,fri,sat` for a six-day week.

## Limits
- One time zone (IST) and fixed times (10:00 ask, 16:00 reminder, 16:30 Today, 23:00 deadline, 23:45 close)
  for the whole team.
- A day's updates appear on the dashboard at the 23:45 close; the Today view shows who answered at 10:00 and
  16:30, or when run by hand.
- Answers after the deadline (23:00, or 23:30 for the last two questions) are not collected for that day: the
  person is told the standup has closed. An answer typed in the first question's thread after the reminder
  went out isn't collected either; the reminder asks them to answer it instead.
- An update can't be edited once it's posted, and out of office is typed ("ooo until <date>"), not a button:
  both need Slack buttons on the questions, which the platform doesn't offer yet.
- Attendance has one row per person for each close, latest on top, not one per month.
- The Person picker lists every name in the account's task agent findings, not only the team.

# Recurring Issue Hunter

Finds the problems on an account that keep coming back, and keeps one ticket per problem:

1. Once a week, groups the last 4 weeks of the account's alerts by workload or resource (every
   restart of a workload counts as that workload) and by instance-alarm fleet (one metric's alarms
   on many instances are one problem). A group is recurring when it fired in 3 of the 4 weeks, 5
   times or more, with at least one HIGH or CRITICAL alert. Heartbeats and autoscaling alarms are
   left out.
2. Tells problems from alert noise: volume alerts, planned maintenance and alerts the investigation
   calls false positives are listed, not ticketed.
3. Works out the cause: from the newest investigation of the problem when there is one, else from
   the newest alert's evidence and the account's read tools.
4. Asks a person to open one ticket per problem, with what keeps happening, why, one proposed fix
   and how to confirm it worked. **Every ticket waits for approval** (Approvals, or the run's page),
   whatever the install's mode is. At most 5 asks wait at a time.
5. Every week after, adds the new counts to the ticket, and says when the problem stopped. It never
   closes a ticket, and never asks again for a problem a person rejected unless it went quiet and
   came back.

Works on Kubernetes, AWS, Azure and GCP accounts. Needs nothing else to list the problems on its
page. Optional: a tracker (GitHub, GitLab or Jira) for the tickets; set `tracker_project`.

Before installing:
- Install with the mode set to run on its own (auto): the task agent only reads, and the one thing
  it changes — opening a ticket — asks inside its own automation. In ask mode every weekly search
  asks too.
- Link the tracker's integration to the account, and set `tracker_project` to exactly the repository
  (owner/name) or Jira key where tickets should go.
- Put demo or load-test namespaces in `exclude_namespaces`: their workloads break on purpose.

Limits in this version: the problem's cause is read from investigations, not re-run; it opens no
fix pull request.

# Recurring Issue Hunter

Finds the problems on an account that keep coming back, and writes each one up, ready to become a
ticket:

1. Once a week, groups the last 4 weeks of the account's alerts by alert on each workload or
   resource (every restart of a workload counts as that workload) and by instance-alarm fleet (one
   metric's alarms on many instances are one problem). A group is recurring when it fired in 3 of
   the 4 weeks, 5 times or more, with at least one HIGH or CRITICAL alert. Heartbeats and
   autoscaling alarms are left out.
2. Tells problems from alert noise: volume alerts, planned maintenance and alerts the investigation
   calls false positives are written up as tuning work for the alert.
3. Works out the cause: from the newest investigation or incident of the problem when there is one,
   else from the newest alert's evidence and the account's read tools. At most 5 new problems a run.
4. Lists each problem on its page with what keeps happening, why, the evidence, one proposed fix and
   how to confirm it worked. **Create ticket** on a problem opens the ticket in any ticket
   integration the tenant has, with that text.
5. With a tracker linked, finds the ticket opened for each problem and adds the new counts to it
   every week, and says when the problem stopped. It never opens or closes a ticket itself.

Works on Kubernetes, AWS, Azure and GCP accounts. Needs nothing else to list the problems on its
page. Optional: a tracker (GitHub, GitLab or Jira) for the weekly comments; set `tracker_project`.

Before installing:
- Install with the mode set to run on its own (auto): the task agent only reads, and comments only
  on tickets a person opened.
- Set `namespaces` to the namespaces you care about when other namespaces are busier: a run looks at the top 50 problems, so a busy namespace can crowd out the rest. Problems with no namespace (cloud alarms) are always kept.
- Put demo or load-test namespaces in `exclude_namespaces`: their workloads break on purpose.

Limits in this version: the problem's cause is read from investigations, not re-run; it opens no
fix pull request.

# Bad Rollout

When a Deployment's pods start failing right after a new version rolled out, decides whether the new
version caused it and rolls the Deployment back one version: on its own where the account is only in
non-production environments, after a person approves everywhere else.

Example: `orders-api` gets a new image at 10:02 (revision 14). From 10:04 its pods crash-loop and the
in-cluster agent raises an alert. Before any AI runs, the platform reads the cluster: revision 14 is the
newest version, 2 minutes old, and its pods are failing, so the run starts. The task agent finds the
errors began after 10:02 and revision 13 ran without them for 3 days, and rolls back. The rollback step
reads the cluster again, finds the same facts, restores revision 13 (now revision 15), marks the
Deployment, and waits up to 5 minutes for it to be available.

**What starts it:** the in-cluster agent's crash-loop and image-pull alerts, and the Prometheus alerts
`KubePodCrashLooping` and `KubePodNotReady` it forwards, on a Deployment's pods. A run is skipped, with
the reason on the run, unless the running version is the Deployment's newest, deployed in the last 3
hours, and failing now; skipped runs cost nothing and don't count against the daily limit. Each
Deployment and version gets at most one run per 90 minutes.

**What it may change:** only the alert's Deployment, and only one version back. The rollback step
checks the cluster at the moment it changes anything, whatever the alert or the model said, and changes
nothing if the Deployment moved on since it was read. It refuses Deployments that Argo CD, Flux or
another controller manages, paused rollouts, `kube-system` and the Nudgebee agent's namespace, and a
version the task agent already rolled back from.

**What it reports:** one finding per run on the Deployment, and the number of rollbacks per week,
counted by the platform from the runs that succeeded. When Helm or CI deployed the bad version, the
finding names the commit to revert, since the next deploy would bring it back.

Needs: the Nudgebee agent installed with write access (the read-only install can't patch a
Deployment). Optional: Argo CD, to name what to revert for an application; GitHub or GitLab, to find the
commit behind a Helm or CI deploy.

Limits in this version:
- Deployments only, alerts on their pods only. Error-rate alerts don't start it.
- No Argo CD rollback and no revert pull request: for those it writes what to revert.
- Nothing checks the Deployment after a person approves a rollback: the run has ended by then.
- A Nudgebee user's Run of a plain `kubectl rollout undo` is refused while the Deployment still runs
  the version the task agent restored; a person's own kubectl is not.
- On a cluster that deploys many times a day, "deployed in the last 3 hours" is nearly always true, so the
  task agent's verdict decides more there.

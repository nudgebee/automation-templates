# Config Hardening

Works through two Kubernetes configuration gaps in the namespaces you choose, one pull request per workload:

1. **A Deployment with no readiness probe.** The probe copies the container's liveness probe, every field, or is a
   TCP check on a port a Service sends traffic to. Leader-elected Deployments and StatefulSets get none.
2. **A Deployment or StatefulSet with two or more replicas and no PodDisruptionBudget.** It adds one that lets one pod
   at a time be evicted and never lets an unhealthy pod block a node drain. Kubernetes 1.27 or newer only, and never
   where another PodDisruptionBudget or a workload sharing the same labels would overlap.

For each, it asks to open one pull request in the repository that deploys the workload, if that repository is on
the install's **Repositories** list. A person approves every ask and sees exactly what will be added; the code agent
then writes it where the repository keeps that workload's settings (a Helm value, a template, a Kustomize patch) and
opens the pull request. It never merges and never changes the cluster.

After a fix is merged and rolled out, it checks the workload against how it ran before the ask: pods Ready, no more
restarts or OOM kills, and for a PodDisruptionBudget that exactly one selects the pods and allows an eviction. The
page counts the gaps fixed this way per week. If the workload got worse after the rollout, it says so and names the
pull request and anything else that rolled out with it.

It reports for a person, without a pull request: containers with no resource requests (with the rightsizing
recommendation that Optimise's Raise PR writes), containers that may run as root, and ServiceAccount tokens that are
mounted.

Needs: the GitHub integration, the **Namespaces** and **Repositories** settings, and Nudgebee's in-cluster agent.

Limits in this version:
- GitHub only.
- The Repositories list is followed by the task agent's instructions and checked again on the next run; the
  platform can't yet enforce it inside the automation.
- An ask nobody answers within 4 hours expires; it is asked again after 7 days, at most 3 times.
- Runs started by hand report and ask for nothing.
- If a run's plan is too large to keep, a fix may be counted twice.

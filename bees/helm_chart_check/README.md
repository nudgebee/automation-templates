# Helm Chart Check

Name a Helm release and it reports the installed and latest chart version, how far behind it is,
whether the chart is deprecated, and the file in git that sets the version. It only reports.

Ask in chat (`@helm_chart_check monitoring/grafana`) or use Run now and write the release in the
note.

## Needs
- A Nudgebee server with the `helm_release_list` tool.
- A cluster agent that has `list_helm_releases` (0.1.33 or later). Chart home, sources and the
  deprecated mark from the cluster also need `runner.helmReleaseDiscovery=true`; without it
  releases are read from object labels.
- `helm show chart` and `helm show readme` must reach the chart repository from where the agent's commands run.

## Limits
- A chart Argo CD renders is not a Helm release; it is found only by its Application name.
- Code search covers default branches, so a pin on another branch is not found.
- A release installed without `--version` has no line that sets it.

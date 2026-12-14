---
name: chart-latest
description: Find the latest stable version of a release's chart, how far behind the release is, and whether the chart is deprecated or has moved. Use after find-version-pin.
---
# Latest version and deprecation

A Helm release does not record where its chart came from, so you find the repository and prove it is
the right one before you trust its versions.

## 1. A candidate repository
Take the first that exists:
1. the repository the version pin names (find-version-pin), an Argo CD source or a Flux
   `HelmRepository`;
2. the `helm repo add` line or `oci://` address in the README of the repository in the release's
   `sources` or `home` (`gh api "repos/<owner>/<name>/readme" --jq .content | base64 -d`);
3. none: the latest version is `unknown`.

A dependency of a local wrapper chart is checked against the dependency's own repository.

## 2. Prove it
`helm show chart <chart> --repo <url> --version <installed>`, or for OCI
`helm show chart oci://<registry>/<path>/<chart> --version <installed>`.
- It must succeed.
- When the release has `home` or `sources`, they must overlap the ones shown. A copy or mirror of a
  chart often does not: reject it.
- When the release has neither (label mode, old agent), accept only a repository that came from the
  person's own files or from the chart's official README.

One command per call, with no pipes. A download that times out: try once more, then `unknown` with
the error.

## 3. Latest stable
The same command without `--version` (and without `--devel`). Its `version` is the latest. Never
download `index.yaml`: it is megabytes long.

## 4. Deprecated or moved
- Deprecated when the installed or the latest chart says `deprecated: true`.
- **Always, before you report a latest version,** read the repository's README for this chart:
  `helm show readme <chart> --repo <url>` (or the `oci://` form). A chart can move without being
  marked `deprecated`: look for "deprecated", "moved", "migration" or "no longer maintained". A notice
  that moves the chart for users like this one counts as deprecated, even when `deprecated` is
  false, and the latest version is then the successor's.
- Follow a successor it names: prove it with `helm show chart`, and report both: "deprecated here
  at X; the successor <repository> is at Y". Count how far behind against the successor, and say
  that you did.

## 5. How far behind
Compare installed and latest by their first differing number; ignore a leading `v`.

| Installed → latest | Say |
|---|---|
| 28.3.0 → 31.0.0 | 3 major versions behind |
| 8.5.1 → 8.9.0 | 4 minor versions behind |
| v1.14.2 → v1.14.7 | 5 patch versions behind |
| 0.28.0 → 0.31.0 | 3 minor versions behind |
| 5.0.0 → 5.0.0 | up to date |
| installed newer than latest | ahead of this repository: check it is the right one |

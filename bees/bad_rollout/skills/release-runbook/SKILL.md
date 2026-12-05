---
name: release-runbook
description: What makes a rollback of a bad Deployment version unsafe even when the new version caused the failure. Use before running rollback_workload. Teams replace it with their own.
---
# Release runbook (a default; replace it with your team's)

Rolling back runs the previous version's pod template again, against today's database, queues and
config. Don't roll back, and recommend instead, when any of these holds:

1. **A migration ran with the new version.** An init container or job named like `migrate`, `flyway`,
   `liquibase`, `alembic` or `db-upgrade` ran for it, or its pull request has a `migration` or `schema`
   label. The previous version may not run against the new schema. Page the owning team.
2. **The previous version's config is gone.** A ConfigMap or Secret its pod template references no
   longer exists (`kubectl get configmap,secret <names> -n <namespace>`).
3. **The new version changed a queue or topic format** other services already read.
4. **The change is a feature flag**, not code: turn the flag off in the flag tool instead.

When an item can't be checked, say which one and why, and decide as if it held.

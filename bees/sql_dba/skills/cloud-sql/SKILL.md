---
name: cloud-sql
description: For a database with a gcp entry in resources - check the entry, then read the Cloud SQL instance's state, incidents, scheduled maintenance, recovery settings and deadlock logs, through the entry's GCP account.
---
# Cloud SQL

For each database whose `resources` entry is `gcp:<account>:<project>:<instance>`. `<account>` is
the Nudgebee GCP account's name exactly as Nudgebee shows it (spaces kept), `<project>` the GCP
project id, `<instance>` the Cloud SQL instance id. An entry whose account name, project or
instance holds `:` or `,` is malformed (agent step 1): the project id never stands in for the
account. Run these after the database's SQL checks: if the run is short of turns, these are what
gets left out.

## Every call
- `gcloud_execute`, with `account` = the entry's `<account>` and `--project <project>` in the
  command. Never call GCP for an entry without its `account`, and never use the run's own GCP
  account in its place.
- Times come from the database's preflight row: `now_utc`, `day_ago_utc`, `incident_since_utc`.
  Never work a time out yourself.
- Only reads: `sql instances describe`, `sql operations list`, `logging read`. Ask only for the
  fields written here: never an IP address, a connection name, a service account or a host name.
- A call that fails is not sent again as it was. Its check is not run; say why in `evidence`. A
  failed cloud read never fails the database's SQL checks.
- Quote errors and log lines without service-account emails, IP addresses or host names: write
  `<service account>`, `<ip>`, `<host>` in their place.

## 1. The entry check (`resource`)
Every sweep that reads the instance starts here; the hygiene sweep always runs it:
`gcloud sql instances describe <instance> --project <project> --format='json(state,databaseVersion,settings.backupConfiguration.enabled,settings.backupConfiguration.pointInTimeRecoveryEnabled,settings.backupConfiguration.binaryLogEnabled,settings.storageAutoResize,masterInstanceName,scheduledMaintenance.startTime)'`

It passes when the call answers and the engine matches the entry's: `postgres` with a
`databaseVersion` that starts with `POSTGRES_`, `mysql` with `MYSQL_`, `mssql` with `SQLSERVER_`.

In the hygiene sweep: `checked` `{target, check: resource}`. When it fails, one finding,
`check: resource`, `severity: warning`, no `next` (the install's to fix, like preflight's), with:
- `HTTPError 404` ("instance does not exist") or a project "not found or deleted": title "Cloud SQL
  <instance> not found in <project>"; fix: correct the database's `resources` entry;
- a refusal that names the account or cross-account access (no `[account: <name>]` before it):
  title "can't read GCP account <account>"; fix: add that GCP account to this install, and turn on
  cross-account access for the tenant;
- `HTTPError 403` or "not authorized": title "GCP account <account> can't describe Cloud SQL"; fix:
  give its service account `roles/cloudsql.viewer`;
- another engine: title "Cloud SQL <instance> runs <databaseVersion>, the entry says <engine>"; fix:
  point the entry at the instance this database is on.

A failed entry gets no other cloud read this run, in any sweep (an incident read already sent in
its turn is not used); the other sweeps say so in `evidence`. It puts none of the three hygiene
checks below in `checked` and gives no finding from them.

**A database that failed preflight** with `unreachable` and has a `gcp:` entry: send the same
describe once this run (whatever the sweep). When it answers and `state` is not `RUNNABLE`
(`STOPPED`, `SUSPENDED`, `MAINTENANCE`, `FAILED`, ...), add the line "Cloud SQL instance state:
<state>" to the `unreachable` finding's `detail`. That is all: no other finding, no `checked`
entry, and the database stays "not checked". A call that fails, or a `RUNNABLE` state, adds
nothing.

## 2. Hygiene sweep
Send `cloudsql_incidents`'s call in the same turn as the entry check; use its answer only when
the entry check passed. When the entry check passed, the three checks below go into `checked` whenever their call
answered (`cloudsql_maintenance` and `cloudsql_recovery` read the entry check's answer).

### `cloudsql_incidents`
Failovers, HA auto restarts and failed backups since `incident_since_utc` (26 hours back: the
overlap covers a sweep that starts later than yesterday's):
`gcloud sql operations list --instance <instance> --project <project> --verbosity=error --filter='startTime>="<incident_since_utc>" AND (operationType:(FAILOVER AUTO_RESTART) OR (operationType:(BACKUP_VOLUME ENHANCED_BACKUP ADVANCED_BACKUP) AND error:*))' --limit 20 --format='json(operationType,status,startTime,error.errors[0].code)'`
Copy the filter as written: `gcloud` filters by type before `--limit`.
- Any row: one finding, `severity: warning`, `next: ticket`, title "<n> Cloud SQL incidents since
  <incident_since_utc>" (n = how many rows the call returned). `detail` one line per row as read:
  start time, type, status, error code. `fix`, per type present:
  - a failover or auto restart: find what failed the primary (the instance's logs at that time;
    an HA failover also moves the zone);
  - a failed backup: check the backup's error in the console and the instance's free storage; a
    missed backup shortens the recovery window.

  A failover a person ran counts too: it is still a failover, and the person who ran it can
  dismiss the finding.
- `[]`: checked only.

### `cloudsql_maintenance`
From the entry check: `scheduledMaintenance.startTime` present. One finding, `severity: info`, no
`next`, title "Maintenance scheduled for <startTime>" (as read), fix: "Expect a restart in that
window; reschedule it in the console if it falls in peak hours." Absent: checked only.

### `cloudsql_recovery`
From the entry check, on a primary only. A replica (`masterInstanceName` present) is not judged:
Cloud SQL replicas can't have automated backups; `evidence` says "replica of <masterInstanceName>".
On a primary, list each of these whose key is `false`:
- `backupConfiguration.enabled`: "automated backups off";
- PostgreSQL and SQL Server `pointInTimeRecoveryEnabled`, or MySQL `binaryLogEnabled`:
  "point-in-time recovery off";
- `storageAutoResize`: "storage auto-resize off".

Any: one finding, `severity: info`, no `next`, title "Cloud SQL recovery settings off", `detail`
one line per item, fix: "Turn on <items> for <instance> in the console (Backups, Storage)."; on
SQL Server with point-in-time recovery off, add "turning it on restarts the instance". A
missing key is not read: `evidence` says which, and it is never reported as off. None off: checked
only.

A replica or a missing key still puts `cloudsql_recovery` in `checked`: the check ran, with nothing
to report or nothing to read. Neither makes the verdict `partial`; only a failed call does.

## 3. Performance sweep
No Cloud SQL read: load numbers for Cloud SQL come in a later version. The entry check is not run
either; `evidence` says "Cloud SQL load: not read by this version". That is not a check that
failed: it doesn't make the verdict `partial`.

## 4. Deadlocks sweep
PostgreSQL and MySQL only (SQL Server reads `system_health` from SQL, as before). After the entry
check, the deadlocks skill reads the instance's Cloud SQL logs with the entry's
`account`, `--project` and `resource.labels.database_id="<project>:<instance>"`. Its result only
feeds the deadlocks skill's metrics and notes: no `checked` entry and no finding of its own.

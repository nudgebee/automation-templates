---
name: cloud-rds
description: For a database with an aws entry in resources - check the entry, then read the RDS instance's settings, events, replica lag, exported error log, CloudWatch load, Enhanced Monitoring OS numbers and Performance Insights top statements, through the entry's AWS account.
---
# RDS and Aurora

For each database whose `resources` entry is `aws:<account>:<region>:<id>`. `<id>` is the DB
instance identifier, or `cluster/<cluster id>` for Aurora. Run these after the database's SQL
checks: if the run is short of turns, these are what gets left out.

## Every call
- `aws_execute`, with `account` = the entry's `<account>` and `--region <region>` in the command.
  Never call AWS for an entry without its `account`, and never use the run's own AWS account in its
  place.
- Times come from the database's preflight row: `now_utc`, `hour_ago_utc`, `day_ago_utc`. Never
  work a time out yourself. In a `logs start-query` the time is written `YYYY-MM-DDTHH:MM:SSZ`
  (MySQL's row gives `YYYY-MM-DD HH:MM:SS`: put `T` for the space and add `Z`), or it is not
  read as a time.
- A Logs Insights query (`logs start-query`) is read with `aws logs get-query-results --region
  <region> --query-id <id> --query '{status:status,results:results}'` in the turn after it
  started. Still `Scheduled` or `Running`: read it once more, after this entry's other calls, as
  `aws logs get-query-results --region <region> --query-id <id> --query '{status:status,results:results,scanned:statistics.bytesScanned}'`
  (a different call, so it is not answered from the first). Never a third read.
- Only reads: `describe-*`, `get-*`, `list-*`, and `logs start-query` (a CloudWatch Logs Insights
  query, which reads). Performance Insights groups by `db.sql_tokenized`
  only, never by `db.sql`: `db.sql` holds the statements' values.
- A call that fails is not sent again as it was. Its check is not run; say why in `evidence`. A
  failed cloud read never fails the database's SQL checks.

## 1. The entry check (`resource`)
Every sweep that reads the instance starts here; the hygiene sweep always runs it.
- An instance:
  `aws rds describe-db-instances --region <region> --db-instance-identifier <id> --query 'DBInstances[0].{engine:Engine,status:DBInstanceStatus,resource_id:DbiResourceId,pi:PerformanceInsightsEnabled,logs:EnabledCloudwatchLogsExports,monitoring:MonitoringInterval,replica_of:ReadReplicaSourceDBInstanceIdentifier,cluster:DBClusterIdentifier}'`
- Aurora (`cluster/<cluster id>`):
  `aws rds describe-db-clusters --region <region> --db-cluster-identifier <cluster id> --query 'DBClusters[0].{engine:Engine,status:Status,logs:EnabledCloudwatchLogsExports,writer:DBClusterMembers[?IsClusterWriter].DBInstanceIdentifier | [0]}'`,
  then the first command for `writer`. The writer instance is what CloudWatch and Performance
  Insights read; the cluster is what the events and logs name.

It passes when the call answers and the engine matches the entry's: `postgres` with `postgres` or
`aurora-postgresql`; `mysql` with `mysql`, `mariadb` or `aurora-mysql`; `mssql` with an engine that
starts with `sqlserver`. (`aurora` alone is Aurora MySQL 5.6: it matches `mysql`.) An Aurora
cluster with no writer (a failover in progress): its cloud reads are not run this sweep, no
finding, and `evidence` says so.

In the hygiene sweep: `checked` `{target, check: resource}`. When it fails, one finding,
`check: resource`, `severity: warning`, no `next` (the install's to fix, like preflight's), with:
- the instance or cluster not found: title "RDS <id> not found in <region>"; fix: correct the
  database's `resources` entry;
- a refusal that names the account or cross-account access: title "can't read AWS account
  <account>"; fix: add that cloud account to this install, and turn on cross-account access for
  the tenant;
- access denied: title "AWS account <account> can't describe RDS"; fix: give its Nudgebee role
  read access to RDS (`ReadOnlyAccess` covers it);
- another engine: title "RDS <id> runs <engine>, the entry says <engine>"; fix: point the entry at
  the instance this database is on.

A failed entry gets no other cloud read this run, in any sweep; the other sweeps say so in
`evidence`.

## 2. Hygiene sweep
Send these in the same turn as the entry check where they don't need its answer.

### `rds_sources`
From the entry check: Performance Insights off (`pi` false), the engine's log not exported to
CloudWatch (`logs` without `postgresql` for PostgreSQL, `error` for MySQL and SQL Server), or
Enhanced Monitoring off (`monitoring` 0 or empty). Any of them: one finding, `severity: info`,
title "Not sent to Nudgebee: <what>", `detail` one line per item, and the fix per item: "turn on
Performance Insights for <id> (the free tier keeps 7 days)", "export the <log> log of <id> to
CloudWatch Logs (rds_error_log reads it only then)", "turn on Enhanced Monitoring for <id>: OS
memory, swap, disk and CPU steal that the CloudWatch metrics don't show". None: checked only.

### `rds_error_log`
Only when the engine's log is exported (`logs` holds `error` for SQL Server and MySQL,
`postgresql` for PostgreSQL). Not exported: not read, and `rds_sources` says so; it is not a check
that failed. The log is never downloaded.

Log group: `/aws/rds/instance/<id>/<log>` (Aurora: `/aws/rds/cluster/<cluster id>/<log>`), with
`<log>` = `error` or `postgresql`. In the turn after the entry check, ONE CloudWatch Logs Insights
query for the engine (one scan of the log; `<texts>` is the engine's texts below, joined by `|`):
`aws logs start-query --region <region> --log-group-name <group> --start-time <day_ago_utc> --end-time <now_utc> --query-string "parse @message /(?<hit><texts>)/ | filter ispresent(hit) | stats count(*) as n, min(@timestamp) as first, max(@timestamp) as last, earliest(@message) as line by hit" --query queryId --output text`

| engine | text matched (`hit`) | class | severity |
|---|---|---|---|
| mssql | `taking longer than 15 seconds to complete` | `io_slow` | warning |
| mssql | `succeeded after failing` | `io_retry` | warning |
| mssql | `Error: 9002,` / `Error: 1105,` | `log_or_file_full` | critical |
| postgres | `PANIC:` / `terminating connection because of crash of another server process` | `crash` | critical |
| postgres | `No space left on device` | `disk_full` | critical |
| postgres | `must be vacuumed within` / `to avoid wraparound` | `wraparound` | critical |
| postgres | `out of memory` | `memory` | warning |
| postgres | `checkpoints are occurring too frequently` | `checkpoints` | warning |
| postgres | `remaining connection slots are reserved` | `connections` | warning |
| mysql | `got signal` / `Starting crash recovery` | `crash` | critical |
| mysql | `Database page corruption` | `corruption` | critical |
| mysql | `Semaphore wait has lasted` | `semaphore` | critical |
| mysql | `Out of memory` | `memory` | warning |
| mysql | `Too many connections` | `connections` | warning |

(`/` separates two texts of one class; each is its own alternative in `<texts>`.) SQL Server's
823, 824 and memory errors are not here: hygiene-sqlserver's `sql_errors` reads them from
`system_health` on every SQL Server.

Read it as "Every call" says. Then:
- `Complete` with no rows: `checked` only.
- `Complete` with rows: `checked` and ONE finding, `check: rds_error_log`, `severity` = the worst
  class found, `next: ticket`, title "<classes, comma-separated> in the <engine> error log", no
  `value`. `detail`: one line per row, as read: its class, `n`, `first`, `last`, and `line` with
  any IP address or host name replaced by `<host>` and, in a PostgreSQL line, the
  `user@database` part replaced by `<user>@<db>`. A line that holds statement text (`STATEMENT:`)
  is never quoted.
- Not `Complete` after the second read, or a call that failed: neither `checked` nor a finding
  (the check could not run), and `evidence` says why (the status or the error).

Fix, per class: `io_slow`/`io_retry` the storage is slow or failing (the instance's events, a
storage type with more IOPS); `log_or_file_full` see hygiene_log_space and hygiene_file_space;
`crash`, `corruption`, `semaphore` the instance's events and a support case; `disk_full` add
storage or turn storage autoscaling on; `wraparound` VACUUM (FREEZE) the oldest tables now;
`memory` a bigger instance class, or less memory per connection; `checkpoints` raise
`max_wal_size`; `connections` the application's connection pooling.

### `rds_events`
`aws rds describe-events --region <region> --source-type db-instance --source-identifier <id> --duration 1440 --query 'Events[].{time:Date,categories:EventCategories,message:Message}'`
(Aurora: `--source-type db-cluster --source-identifier <cluster id>`).
Any events: one finding, title "<n> RDS events in the last 24 hours" (n = how many the call
returned, at most 20 listed), `detail` one line per event: time, categories, message. `warning`,
with `next: ticket`, when an event's categories include `failover`, `failure` or `low storage`;
otherwise `info`. No events: checked only.

### `rds_replica_lag`
Only when `replica_of` is set (a read replica):
`aws cloudwatch get-metric-statistics --region <region> --namespace AWS/RDS --metric-name ReplicaLag --dimensions Name=DBInstanceIdentifier,Value=<id> --start-time <hour_ago_utc> --end-time <now_utc> --period 300 --statistics Maximum --query '{over_60:length(Datapoints[?Maximum >= `60`]), max:max(Datapoints[].Maximum)}'`
- `over_60` above 0: one finding, `severity: warning`, `next: ticket`, title "Replica lag up to
  <max> s in the last hour", `value` = `max`, `unit: seconds`. Fix: find what holds the replica
  back (a long query on it, a write burst on <replica_of>, a smaller instance class).
- Otherwise checked only. Never `critical`: one sweep a day can't tell a spike from a lag that
  stays.

## 3. Performance sweep: `rds_load`
After the entry check, in one turn:
- CloudWatch, the last 24 hours as one period, each statistic worked out by CloudWatch (the
  maximum CPU is the highest minute):
  `aws cloudwatch get-metric-data --region <region> --start-time <day_ago_utc> --end-time <now_utc> --metric-data-queries '[{"Id":"cpu_avg_percent","MetricStat":{"Metric":{"Namespace":"AWS/RDS","MetricName":"CPUUtilization","Dimensions":[{"Name":"DBInstanceIdentifier","Value":"<instance>"}]},"Period":86400,"Stat":"Average"},"ReturnData":true},{"Id":"cpu_max_percent","MetricStat":{"Metric":{"Namespace":"AWS/RDS","MetricName":"CPUUtilization","Dimensions":[{"Name":"DBInstanceIdentifier","Value":"<instance>"}]},"Period":86400,"Stat":"Maximum"},"ReturnData":true},{"Id":"m","MetricStat":{"Metric":{"Namespace":"AWS/RDS","MetricName":"FreeableMemory","Dimensions":[{"Name":"DBInstanceIdentifier","Value":"<instance>"}]},"Period":86400,"Stat":"Minimum"},"ReturnData":false},{"Id":"connections_max","MetricStat":{"Metric":{"Namespace":"AWS/RDS","MetricName":"DatabaseConnections","Dimensions":[{"Name":"DBInstanceIdentifier","Value":"<instance>"}]},"Period":86400,"Stat":"Maximum"},"ReturnData":true},{"Id":"r","MetricStat":{"Metric":{"Namespace":"AWS/RDS","MetricName":"ReadLatency","Dimensions":[{"Name":"DBInstanceIdentifier","Value":"<instance>"}]},"Period":86400,"Stat":"Average"},"ReturnData":false},{"Id":"w","MetricStat":{"Metric":{"Namespace":"AWS/RDS","MetricName":"WriteLatency","Dimensions":[{"Name":"DBInstanceIdentifier","Value":"<instance>"}]},"Period":86400,"Stat":"Average"},"ReturnData":false},{"Id":"free_memory_min_mb","Expression":"m/1048576"},{"Id":"read_latency_avg_ms","Expression":"r*1000"},{"Id":"write_latency_avg_ms","Expression":"w*1000"}]' --query 'MetricDataResults[].{id:Id,value:Values[0]}'`
  `<instance>` is the instance identifier (Aurora: the writer).
- With `monitoring` above 0, Enhanced Monitoring's OS numbers for the same 24 hours, as one
  CloudWatch Logs Insights query (never `processList`: process names hold users, databases and
  client addresses):
  `aws logs start-query --region <region> --log-group-name RDSOSMetrics --start-time <day_ago_utc> --end-time <now_utc> --query-string "<os query>" --query queryId --output text`
  where `<os query>` is, for PostgreSQL and MySQL (Linux):
  `filter @logStream = '<resource_id>' | stats avg(cpuUtilization.steal) as s, avg(cpuUtilization.wait) as w, max(swap.out) as so, min((memory.free + memory.cached + memory.buffers) * 100 / memory.total) as am by bin(1h) | stats max(s) as cpu_steal_max_hourly_percent, max(w) as io_wait_max_hourly_percent, max(so) as swap_out_max_kb_per_s, min(am) as available_memory_min_percent`
  and for SQL Server (Windows):
  `filter @logStream = '<resource_id>' | stats min(memory.physAvailKb * 100 / memory.physTotKb) as available_memory_min_percent, max(memory.commitTotKb * 100 / memory.commitLimitKb) as commit_max_percent, max(memory.sqlServerTotKb / 1024) as sql_server_memory_max_mb`
  (`<resource_id>` from the entry check; Aurora: the writer's). Read it as "Every call" says.
- With `pi` true, Performance Insights, the ten statements with the most load in the last 24
  hours:
  `aws pi describe-dimension-keys --region <region> --service-type RDS --identifier <resource_id> --start-time <day_ago_utc> --end-time <now_utc> --metric db.load.avg --group-by '{"Group":"db.sql_tokenized","Dimensions":["db.sql_tokenized.id","db.sql_tokenized.statement"],"Limit":10}' --query 'Keys[].{load:Total,id:Dimensions."db.sql_tokenized.id",statement:Dimensions."db.sql_tokenized.statement"}'`

Either answered: `checked` `{target, check: rds_load}` and one finding, `check: rds_load`,
`severity: info`, title "RDS load, last 24 hours". `detail`: first one line with each CloudWatch
value, with its name and unit (CPU average and maximum %, connections maximum, freeable memory
minimum MB, read and write latency average ms), to one decimal; then, from Performance Insights,
a Markdown table, one row per statement in the order returned:

```
| # | Statement | Load (AAS) |
|---|---|---|
| 1 | `<statement>` | <load> |
```

The load is the average active sessions, to two decimals. The statement goes in backticks:
Performance Insights' tokenized form, with `?` in place of values, cut to about 120 characters at
a space (`...` marks the cut), each `|` in it written `\|` and any backtick left out, so the table
holds. With `pi` false: the CloudWatch line and "Performance Insights is off". Neither answered:
not run, and `evidence` says why.

With `monitoring` above 0, a second line after the CloudWatch one: "OS (Enhanced Monitoring, 24
h): " and each value of the OS query's result with its name, as read. The query is not
`Complete` after its second read, or fails: "OS: not read (<status or error>)". It is
facts only: no finding and no check of its own, and it never makes the verdict `partial`.

A SQL Server `query_regression` note, or a PostgreSQL or MySQL statement in `perf_top_sql`, may
cite these numbers ("CPU averaged 71% in the same day"); never compare them yourself.

## 4. Deadlocks sweep
The deadlocks skill reads the instance's logs with the entry's `account`, `--region` and
`<id>` (Aurora: `/aws/rds/cluster/<cluster id>/...`), after the entry check. A new subject's note
also gives the load in the same window the log read used (`<since>` to `<until>`, as the deadlocks
skill sets them; no new times):
- `aws cloudwatch get-metric-statistics --region <region> --namespace AWS/RDS --metric-name CPUUtilization --dimensions Name=DBInstanceIdentifier,Value=<instance> --start-time <since> --end-time <until> --period 300 --statistics Maximum --query 'max(Datapoints[].Maximum)'`,
  and the same for `DatabaseConnections`;
- with `pi` true: `aws pi get-resource-metrics --region <region> --service-type RDS --identifier <resource_id> --start-time <since> --end-time <until> --period-in-seconds 300 --metric-queries '[{"Metric":"db.load.avg"}]' --query 'max(MetricList[0].DataPoints[].Value)'`.

Put them in the note's `detail` as read: "in the window: CPU up to <cpu>%, up to <n> connections,
load up to <load>". A call that fails is left out.

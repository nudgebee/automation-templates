---
name: cloud-rds
description: For a database with an aws entry in resources - check the entry, then read the RDS instance's settings, events, replica lag, CloudWatch load and Performance Insights top statements, through the entry's AWS account.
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
  work a time out yourself.
- Only reads: `describe-*`, `get-*`, `list-*`. Performance Insights groups by `db.sql_tokenized`
  only, never by `db.sql`: `db.sql` holds the statements' values.
- A call that fails is not sent again as it was. Its check is not run; say why in `evidence`. A
  failed cloud read never fails the database's SQL checks.

## 1. The entry check (`resource`)
Every sweep that reads the instance starts here; the hygiene sweep always runs it.
- An instance:
  `aws rds describe-db-instances --region <region> --db-instance-identifier <id> --query 'DBInstances[0].{engine:Engine,status:DBInstanceStatus,resource_id:DbiResourceId,pi:PerformanceInsightsEnabled,logs:EnabledCloudwatchLogsExports,replica_of:ReadReplicaSourceDBInstanceIdentifier,cluster:DBClusterIdentifier}'`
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
From the entry check: Performance Insights off (`pi` false), or the engine's log not exported to
CloudWatch (`logs` without `postgresql` for PostgreSQL, `error` for MySQL and SQL Server). Either
one: one finding, `severity: info`, title "Not sent to Nudgebee: <what>", `detail` one line per
item, and the fix per item: "turn on Performance Insights for <id> (the free tier keeps 7 days)",
"export the <log> log of <id> to CloudWatch Logs". Neither: checked only.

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

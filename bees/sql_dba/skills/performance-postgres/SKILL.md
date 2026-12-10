---
name: performance-postgres
description: The daily performance sweep for one PostgreSQL database - the statements that took the most time since the statistics were last reset, from pg_stat_statements.
---
# PostgreSQL performance

One check, `perf_top_sql`, the finding SQL Server's sweep writes too. You report no metrics and no
notes for PostgreSQL yet: a regression needs a platform rule that turns a counter's growth into a
rate between sweeps, and that rule doesn't exist yet. Never decide that a statement got slower.

Send each query as ONE line, with no semicolon.

## 1. Can it be read
`SELECT current_setting('server_version_num')::int AS version_num, (SELECT count(*) FROM pg_extension WHERE extname = 'pg_stat_statements') AS has_pgss`

- `has_pgss` 0, or `version_num` below 130000 (the time columns below came in PostgreSQL 13): not
  run. No `checked` entry, and `evidence` says why. The hygiene sweep's `hygiene_monitoring_off`
  is the finding for a missing extension.
- Otherwise run step 2. With `version_num` 140000 or more, in the same turn, read when the
  statistics start: `SELECT stats_reset::text AS stats_reset, (now() - stats_reset > interval '30 days') AS reset_over_30_days FROM pg_stat_statements_info`.
  If that read fails (an extension older than 1.9 has no `pg_stat_statements_info`), run step 2
  anyway and use the title without the date.

## 2. Top statements
The ten statements in this database that took the most time since the statistics were last
reset:

`SELECT s.queryid::text AS queryid, s.calls::float AS calls, round(s.total_exec_time::numeric, 0)::float AS total_ms, round(s.mean_exec_time::numeric, 2)::float AS mean_ms, s.rows::float AS rows, round((100.0 * s.total_exec_time / NULLIF(sum(s.total_exec_time) OVER (), 0))::numeric, 1)::float AS percent_of_total, left(regexp_replace(s.query, '\s+', ' ', 'g'), 200) AS query FROM pg_stat_statements s WHERE s.dbid = (SELECT oid FROM pg_database WHERE datname = current_database()) AND s.query !~ 'pg_stat|pg_catalog\.|information_schema\.|pg_extension|pg_class|pg_index|pg_database' ORDER BY s.total_exec_time DESC LIMIT 10`

Statements that read the catalog or the statistics views are left out: they are the sweeps' own
reads, and on a quiet database they would top the list.

The query fails when `pg_stat_statements` is not in `shared_preload_libraries`: not run, and
`evidence` says so.

- `checked`: `{target, check: perf_top_sql}`.
- Rows: one finding, `check: perf_top_sql`, `severity: info`, no `value`. Title "Top statements by
  time since <stats_reset>" (the date as read), or "Top statements by time since the statistics
  were last reset" without it. `detail` lists each row as read: queryid, calls, total and mean ms,
  rows, its share of the database's statement time, and the text. The text is as PostgreSQL keeps
  it, with `$1`, `$2` in place of values. It is the same finding every day, so the report channel
  doesn't repeat it.
- No rows (an idle database, or statistics just reset): no finding, still `checked`.

The totals run from the last reset, not over a day: a statement high on the list may have been slow
weeks ago. Say so in `detail` when `reset_over_30_days` is true.

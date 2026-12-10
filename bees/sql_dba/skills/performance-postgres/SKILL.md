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
  statistics start: `SELECT to_char(stats_reset AT TIME ZONE 'UTC', 'FMDD Mon YYYY') AS stats_reset, (now() - stats_reset > interval '30 days') AS reset_over_30_days FROM pg_stat_statements_info`.
  If that read fails (an extension older than 1.9 has no `pg_stat_statements_info`), run step 2
  anyway and use the title without the date.

## 2. Top statements
The ten statements in this database that took the most time since the statistics were last
reset:

`SELECT to_char(s.calls, 'FM999,999,999,999,990') AS calls, CASE WHEN s.mean_exec_time >= 3597000 THEN round((s.mean_exec_time / 3600000)::numeric, 1) || ' h' WHEN s.mean_exec_time >= 59950 THEN round((s.mean_exec_time / 60000)::numeric, 1) || ' min' WHEN s.mean_exec_time >= 999.995 THEN round((s.mean_exec_time / 1000)::numeric, 1) || ' s' ELSE round(s.mean_exec_time::numeric, 2) || ' ms' END AS mean, CASE WHEN s.total_exec_time >= 3597000 THEN round((s.total_exec_time / 3600000)::numeric, 1) || ' h' WHEN s.total_exec_time >= 59950 THEN round((s.total_exec_time / 60000)::numeric, 1) || ' min' WHEN s.total_exec_time >= 999.995 THEN round((s.total_exec_time / 1000)::numeric, 1) || ' s' ELSE round(s.total_exec_time::numeric, 2) || ' ms' END AS total, round((100.0 * s.total_exec_time / NULLIF(sum(s.total_exec_time) OVER (), 0))::numeric, 1) || '%' AS share, to_char(s.rows, 'FM999,999,999,999,990') AS rows, CASE WHEN length(t.q) <= 120 THEN t.q WHEN left(t.q, 120) ~ '\s\S{0,30}$' THEN regexp_replace(left(t.q, 120), '\s+\S*$', '') || ' ...' ELSE left(t.q, 120) || ' ...' END AS statement FROM pg_stat_statements s CROSS JOIN LATERAL (SELECT replace(replace(btrim(regexp_replace(s.query, '\s+', ' ', 'g')), chr(96), ''), '|', '\|') AS q) t WHERE s.dbid = (SELECT oid FROM pg_database WHERE datname = current_database()) AND s.query !~ 'pg_stat|pg_catalog\.|information_schema\.|pg_extension|pg_class|pg_index|pg_database' ORDER BY s.total_exec_time DESC LIMIT 10`

Statements that read the catalog or the statistics views are left out: they are the sweeps' own
reads, and on a quiet database they would top the list.

The query fails when `pg_stat_statements` is not in `shared_preload_libraries`: not run, and
`evidence` says so.

- `checked`: `{target, check: perf_top_sql}`.
- Rows: one finding, `check: perf_top_sql`, `severity: info`, no `value`. Title "Top statements by
  time since <stats_reset>" (the date as read), or "Top statements by time since the statistics
  were last reset" without it. `detail` is a Markdown table, one row per row read, in its order,
  every cell copied as read (the query already wrote the numbers for people):

  ```
  | # | Statement | Calls | Mean | Total | Share | Rows |
  |---|---|---|---|---|---|---|
  | 1 | `<statement>` | <calls> | <mean> | <total> | <share> | <rows> |
  ```

  The statement goes in backticks, as read: PostgreSQL's text with `$1`, `$2` in place of values,
  cut to about 120 characters (`...` marks the cut), with `|` already written `\|` so the table
  holds. It is the same finding every day, so the report channel doesn't repeat it.
- No rows (an idle database, or statistics just reset): no finding, still `checked`.

The totals run from the last reset, not over a day: a statement high on the list may have been slow
weeks ago. Say so in one line above the table when `reset_over_30_days` is true.

---
name: performance-postgres
description: The daily performance sweep for one PostgreSQL database - the statements that took the most time since the statistics were last reset, and the slow ones that still run with their likely cause, from pg_stat_statements.
---
# PostgreSQL performance

Two parts: `perf_top_sql`, the finding SQL Server's sweep writes too, and slow statements
(`slow_sql`): the `statement_calls` metric and a note for each, from which the platform's
`slow_sql` rule opens "Slow statement still running" when a slow statement ran again since the
sweep before. Never decide that a statement got slower: the numbers run since the statistics
start, and nothing here compares days.

Send each query as ONE line, with no semicolon.

## 1. Can it be read
`SELECT current_setting('server_version_num')::int AS version_num, (SELECT count(*) FROM pg_extension WHERE extname = 'pg_stat_statements') AS has_pgss`

- `has_pgss` 0, or `version_num` below 130000 (the time columns below came in PostgreSQL 13): not
  run. No `checked` entry, and `evidence` says why. The hygiene sweep's `hygiene_monitoring_off`
  is the finding for a missing extension.
- Otherwise run steps 2 and 3, in one turn. With `version_num` 140000 or more, in the same turn, read when the
  statistics start: `SELECT to_char(stats_reset AT TIME ZONE 'UTC', 'FMDD Mon YYYY') AS stats_reset, (now() - stats_reset > interval '30 days') AS reset_over_30_days FROM pg_stat_statements_info`.
  If that read fails (an extension older than 1.9 has no `pg_stat_statements_info`), run step 2
  anyway and use the title without the date.

## 2. Top statements
The ten statements in this database that took the most time since the statistics were last
reset:

`SELECT to_char(s.calls, 'FM999,999,999,999,990') AS calls, CASE WHEN s.mean_exec_time >= 3597000 THEN round((s.mean_exec_time / 3600000)::numeric, 1) || ' h' WHEN s.mean_exec_time >= 59950 THEN round((s.mean_exec_time / 60000)::numeric, 1) || ' min' WHEN s.mean_exec_time >= 999.995 THEN round((s.mean_exec_time / 1000)::numeric, 1) || ' s' ELSE round(s.mean_exec_time::numeric, 2) || ' ms' END AS mean, CASE WHEN s.total_exec_time >= 3597000 THEN round((s.total_exec_time / 3600000)::numeric, 1) || ' h' WHEN s.total_exec_time >= 59950 THEN round((s.total_exec_time / 60000)::numeric, 1) || ' min' WHEN s.total_exec_time >= 999.995 THEN round((s.total_exec_time / 1000)::numeric, 1) || ' s' ELSE round(s.total_exec_time::numeric, 2) || ' ms' END AS total, round((100.0 * s.total_exec_time / NULLIF(sum(s.total_exec_time) OVER (), 0))::numeric, 1) || '%' AS share, to_char(s.rows, 'FM999,999,999,999,990') AS rows, CASE WHEN length(t.q) <= 120 THEN t.q WHEN left(t.q, 120) ~ '[[:space:]][^[:space:]]{0,30}$' THEN regexp_replace(left(t.q, 120), '[[:space:]]+[^[:space:]]*$', '') || ' ...' ELSE left(t.q, 120) || ' ...' END AS statement FROM pg_stat_statements s CROSS JOIN LATERAL (SELECT replace(replace(btrim(regexp_replace(s.query, '[[:space:]]+', ' ', 'g')), chr(96), ''), '|', chr(92) || '|') AS q) t WHERE s.dbid = (SELECT oid FROM pg_database WHERE datname = current_database()) AND s.query !~ 'pg_stat|pg_catalog[.]|information_schema[.]|pg_extension|pg_class|pg_index|pg_database' ORDER BY s.total_exec_time DESC LIMIT 10`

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

## 3. Slow statements (`slow_sql`)
The statements that are slow by their own numbers since the statistics start, at most ten, the
largest share of statement time first, in the same turn as step 2:

`SELECT x.queryid, x.calls AS calls_n, to_char(x.calls, 'FM999,999,999,999,990') AS calls, CASE WHEN x.mean_ms >= 3597000 THEN round((x.mean_ms / 3600000)::numeric, 1) || ' h' WHEN x.mean_ms >= 59950 THEN round((x.mean_ms / 60000)::numeric, 1) || ' min' WHEN x.mean_ms >= 999.995 THEN round((x.mean_ms / 1000)::numeric, 1) || ' s' ELSE round(x.mean_ms::numeric, 2) || ' ms' END AS mean, round(x.share::numeric, 1) || '%' AS share, CASE WHEN x.hit + x.rd > 0 AND 2 * x.rd >= x.hit + x.rd THEN 'reads_from_disk' WHEN x.tmp > 0 THEN 'spills_to_disk' WHEN x.rws >= 10000 * x.calls THEN 'many_rows' ELSE 'unknown' END AS cause, CASE WHEN length(t.q) <= 120 THEN t.q WHEN left(t.q, 120) ~ '[[:space:]][^[:space:]]{0,30}$' THEN regexp_replace(left(t.q, 120), '[[:space:]]+[^[:space:]]*$', '') || ' ...' ELSE left(t.q, 120) || ' ...' END AS statement FROM (SELECT g.*, g.total_ms / g.calls AS mean_ms, 100.0 * g.total_ms / NULLIF(sum(g.total_ms) OVER (), 0) AS share FROM (SELECT s.queryid::text AS queryid, sum(s.calls) AS calls, sum(s.total_exec_time) AS total_ms, sum(s.rows) AS rws, sum(s.shared_blks_hit) AS hit, sum(s.shared_blks_read) AS rd, sum(s.temp_blks_written) AS tmp, min(s.query) AS query FROM pg_stat_statements s WHERE s.dbid = (SELECT oid FROM pg_database WHERE datname = current_database()) AND s.query !~ 'pg_stat|pg_catalog[.]|information_schema[.]|pg_extension|pg_class|pg_index|pg_database' GROUP BY s.queryid) g WHERE g.calls > 0) x CROSS JOIN LATERAL (SELECT replace(replace(btrim(regexp_replace(x.query, '[[:space:]]+', ' ', 'g')), chr(96), ''), '|', chr(92) || '|') AS q) t WHERE (x.mean_ms >= 1000 AND x.calls >= 50) OR (x.share >= 10 AND x.mean_ms >= 200) ORDER BY x.share DESC LIMIT 10`

A statement is slow when its mean is 1 s or more over 50 calls or more, or when it takes 10% or more
of the database's statement time at a mean of 200 ms or more. `cause` is the query's, the first
that holds:
- `reads_from_disk`: half or more of its pages came from disk, not the cache;
- `spills_to_disk`: it wrote temporary files (a sort, hash or group larger than `work_mem`);
- `many_rows`: it returns 10,000 rows or more per call;
- `unknown`: these counters name no single cause.

Never relabel a row: the cause is the query's judgement, not yours.

For each row:
- the metric `{target, metric: statement_calls, subject: <queryid>, value: <calls_n>}`, the
  number as read;
- a note `{target, check: slow_sql, subject: <queryid>}`, written every sweep that reads it:
  - `detail`: the statement in backticks; then "calls <calls>, mean <mean>, <share> of statement
    time, since <stats_reset>" (the cells as read; "since the statistics were last reset" without
    the date); then the cause and its line above;
  - `code`: from its ask (The code agent, in the agent's instructions), or `code agent not asked
    yet (<repo>)` before one; `code not found (repos not set)` without `repos`;
  - `fix`, by cause: `reads_from_disk`: "an index that narrows what it reads, or a smaller working
    set"; `spills_to_disk`: "narrow the sort or group, or an index that matches its ORDER BY";
    `many_rows`: "page or limit it, and select only the columns it needs"; `unknown`: "look at its
    plan by hand". Then, on every cause: "its numbers are totals since the statistics start, so
    after the fix is live reset this statement's counters (PostgreSQL 12 or later:
    `pg_stat_statements_reset` with its queryid), or the finding stays open until new calls
    outweigh the old".
- The code agent is asked about it (`kind: slow_sql`) only when its `slow_sql` line in
  `<bee_metrics>` says `finding open` (it ran again between two sweeps in the last 7 days, and no
  one dismissed it), one statement per ask, the largest share first. A line with no finding state
  (a platform that doesn't give it) or `finding not open`: no ask.

No rows, and the query ran: report `{target, metric: statement_calls, subject: "", value: 0}`, so
the day counts as read and an open `slow_sql` can close. The query failed: neither, and `evidence`
says why. Put no `slow_sql` in `checked`: the platform's rule owns that check.

---
name: performance-mysql
description: The daily performance sweep for one MySQL database - the statements that took the most time since the server started, from performance_schema's statement digests.
---
# MySQL performance

One check, `perf_top_sql`, the finding SQL Server's sweep writes too. You report no metrics and no
notes for MySQL yet: a regression needs a platform rule that turns a counter's growth into a rate
between sweeps, and that rule doesn't exist yet. Never decide that a statement got slower.

`<database>` below is the entry's database, written as a quoted string.

## 1. Can it be read
`SELECT @@performance_schema AS performance_schema, (SELECT ENABLED FROM performance_schema.setup_consumers WHERE NAME = 'statements_digest') AS digest_consumer, (SELECT DATE_FORMAT(MIN(FIRST_SEEN), '%e %b %Y') FROM performance_schema.events_statements_summary_by_digest WHERE SCHEMA_NAME = '<database>') AS since`

- `performance_schema` 0, or `digest_consumer` not `YES`: not run. No `checked` entry, and
  `evidence` says why. The hygiene sweep's `hygiene_monitoring_off` is the finding when
  `performance_schema` is off.
- Otherwise run step 2.

## 2. Top statements
The ten statements in this database that took the most time since the server started (or the
digest table was last truncated):

`SELECT FORMAT(x.calls, 0) AS calls, CASE WHEN x.mean_ms >= 3597000 THEN CONCAT(ROUND(x.mean_ms / 3600000, 1), ' h') WHEN x.mean_ms >= 59950 THEN CONCAT(ROUND(x.mean_ms / 60000, 1), ' min') WHEN x.mean_ms >= 999.995 THEN CONCAT(ROUND(x.mean_ms / 1000, 1), ' s') ELSE CONCAT(ROUND(x.mean_ms, 2), ' ms') END AS mean, CASE WHEN x.total_ms >= 3597000 THEN CONCAT(ROUND(x.total_ms / 3600000, 1), ' h') WHEN x.total_ms >= 59950 THEN CONCAT(ROUND(x.total_ms / 60000, 1), ' min') WHEN x.total_ms >= 999.995 THEN CONCAT(ROUND(x.total_ms / 1000, 1), ' s') ELSE CONCAT(ROUND(x.total_ms, 2), ' ms') END AS total, CONCAT(ROUND(100 * x.total_ms / NULLIF(x.all_ms, 0), 1), '%') AS share, CONCAT(FORMAT(x.rows_examined, 0), ' / ', FORMAT(x.rows_sent, 0)) AS rows_examined_sent, x.reads_far_more, CASE WHEN CHAR_LENGTH(x.q) <= 120 THEN x.q WHEN LOCATE(' ', REVERSE(LEFT(x.q, 120))) BETWEEN 1 AND 31 THEN CONCAT(LEFT(x.q, 120 - LOCATE(' ', REVERSE(LEFT(x.q, 120)))), ' ...') ELSE CONCAT(LEFT(x.q, 120), ' ...') END AS statement FROM (SELECT d.COUNT_STAR AS calls, d.SUM_TIMER_WAIT / 1000000000 AS total_ms, d.AVG_TIMER_WAIT / 1000000000 AS mean_ms, (SELECT SUM(t.SUM_TIMER_WAIT) FROM performance_schema.events_statements_summary_by_digest t WHERE t.SCHEMA_NAME = '<database>' AND t.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@') / 1000000000 AS all_ms, d.SUM_ROWS_EXAMINED AS rows_examined, d.SUM_ROWS_SENT AS rows_sent, CASE WHEN d.SUM_ROWS_EXAMINED >= 100 * GREATEST(d.SUM_ROWS_SENT, 1) THEN 1 ELSE 0 END AS reads_far_more, TRIM(REPLACE(REPLACE(REPLACE(REPLACE(d.DIGEST_TEXT, '\n', ' '), '\r', ' '), CHAR(96 USING utf8mb4), ''), '|', CONCAT(CHAR(92 USING utf8mb4), '|'))) AS q FROM performance_schema.events_statements_summary_by_digest d WHERE d.SCHEMA_NAME = '<database>' AND d.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@' ORDER BY d.SUM_TIMER_WAIT DESC LIMIT 10) x`

- `checked`: `{target, check: perf_top_sql}`.
- Rows: one finding, `check: perf_top_sql`, `severity: info`, no `value`. Title "Top statements by
  time since <since>" (the date as read). `since` is the first time the oldest statement still
  kept was seen, so the counters may cover a little more than that; say so in one line above the
  table. `detail` is then a Markdown table, one row per row read, in its order, every cell copied
  as read (the query already wrote the numbers for people):

  ```
  | # | Statement | Calls | Mean | Total | Share | Rows examined / sent |
  |---|---|---|---|---|---|---|
  | 1 | `<statement>` | <calls> | <mean> | <total> | <share> | <rows_examined_sent> |
  ```

  The statement goes in backticks, as read: MySQL's digest with `?` in place of values, cut to
  about 120 characters (`...` marks the cut), with `|` already written `\|` so the table holds.
  It is the same finding every day, so the report channel doesn't repeat it.
- No rows (an idle database): no finding, still `checked`.

Statements that read `performance_schema`, `information_schema` or `@@` settings are left out:
they are the sweeps' own reads, and on a quiet database they would top the list.

A row with `reads_far_more` 1 reads at least 100 rows for each row it returns: add "(reads far
more rows than it returns)" after its rows cell. That is the query's judgement, not yours.

---
name: performance-mysql
description: The daily performance sweep for one MySQL database - the statements that took the most time since the server started, and the slow ones that ran in the last day with their likely cause, from performance_schema's statement digests.
---
# MySQL performance

Two parts: `perf_top_sql`, the finding SQL Server's sweep writes too, and slow statements
(`slow_sql`): the `statement_calls` metric and a note for each, from which the platform's
`slow_sql` rule opens "Slow statement still running" when a slow statement ran again since the
sweep before. Never decide that a statement got slower: the numbers run since the server started,
and nothing here compares days.

`<database>` below is the entry's database, written as a quoted string.

## 1. Can it be read
`SELECT @@performance_schema AS performance_schema, (SELECT ENABLED FROM performance_schema.setup_consumers WHERE NAME = 'statements_digest') AS digest_consumer, (SELECT DATE_FORMAT(MIN(FIRST_SEEN), '%e %b %Y') FROM performance_schema.events_statements_summary_by_digest WHERE SCHEMA_NAME = '<database>') AS since`

- `performance_schema` 0, or `digest_consumer` not `YES`: not run. No `checked` entry, and
  `evidence` says why. The hygiene sweep's `hygiene_monitoring_off` is the finding when
  `performance_schema` is off.
- Otherwise run steps 2 and 3, in one turn.

## 2. Top statements
The ten statements in this database that took the most time since the server started (or the
digest table was last truncated):

`SELECT FORMAT(x.calls, 0) AS calls, CASE WHEN x.mean_ms >= 3597000 THEN CONCAT(ROUND(x.mean_ms / 3600000, 1), ' h') WHEN x.mean_ms >= 59950 THEN CONCAT(ROUND(x.mean_ms / 60000, 1), ' min') WHEN x.mean_ms >= 999.995 THEN CONCAT(ROUND(x.mean_ms / 1000, 1), ' s') ELSE CONCAT(ROUND(x.mean_ms, 2), ' ms') END AS mean, CASE WHEN x.total_ms >= 3597000 THEN CONCAT(ROUND(x.total_ms / 3600000, 1), ' h') WHEN x.total_ms >= 59950 THEN CONCAT(ROUND(x.total_ms / 60000, 1), ' min') WHEN x.total_ms >= 999.995 THEN CONCAT(ROUND(x.total_ms / 1000, 1), ' s') ELSE CONCAT(ROUND(x.total_ms, 2), ' ms') END AS total, CONCAT(ROUND(100 * x.total_ms / NULLIF(x.all_ms, 0), 1), '%') AS share, CONCAT(FORMAT(x.rows_examined, 0), ' / ', FORMAT(x.rows_sent, 0)) AS rows_examined_sent, x.reads_far_more, CASE WHEN CHAR_LENGTH(x.q) <= 120 THEN x.q WHEN LOCATE(' ', REVERSE(LEFT(x.q, 120))) BETWEEN 1 AND 31 THEN CONCAT(LEFT(x.q, 120 - LOCATE(' ', REVERSE(LEFT(x.q, 120)))), ' ...') ELSE CONCAT(LEFT(x.q, 120), ' ...') END AS statement FROM (SELECT d.COUNT_STAR AS calls, d.SUM_TIMER_WAIT / 1000000000 AS total_ms, d.AVG_TIMER_WAIT / 1000000000 AS mean_ms, (SELECT SUM(t.SUM_TIMER_WAIT) FROM performance_schema.events_statements_summary_by_digest t WHERE t.SCHEMA_NAME = '<database>' AND t.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@') / 1000000000 AS all_ms, d.SUM_ROWS_EXAMINED AS rows_examined, d.SUM_ROWS_SENT AS rows_sent, CASE WHEN d.SUM_ROWS_EXAMINED >= 100 * GREATEST(d.SUM_ROWS_SENT, 1) THEN 1 ELSE 0 END AS reads_far_more, TRIM(REPLACE(REPLACE(REPLACE(REPLACE(d.DIGEST_TEXT, CHAR(10 USING utf8mb4), ' '), CHAR(13 USING utf8mb4), ' '), CHAR(96 USING utf8mb4), ''), '|', CONCAT(CHAR(92 USING utf8mb4), '|'))) AS q FROM performance_schema.events_statements_summary_by_digest d WHERE d.SCHEMA_NAME = '<database>' AND d.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@' ORDER BY d.SUM_TIMER_WAIT DESC LIMIT 10) x`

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

## 3. Slow statements (`slow_sql`)
The statements that are slow by their own numbers and ran in the last 24 hours, at most ten, the
largest share of statement time first, in the same turn as step 2:

`SELECT x.digest, x.calls AS calls_n, FORMAT(x.calls, 0) AS calls, CASE WHEN x.mean_ms >= 3597000 THEN CONCAT(ROUND(x.mean_ms / 3600000, 1), ' h') WHEN x.mean_ms >= 59950 THEN CONCAT(ROUND(x.mean_ms / 60000, 1), ' min') WHEN x.mean_ms >= 999.995 THEN CONCAT(ROUND(x.mean_ms / 1000, 1), ' s') ELSE CONCAT(ROUND(x.mean_ms, 2), ' ms') END AS mean, CONCAT(ROUND(x.share, 1), '%') AS share, CASE WHEN 2 * x.no_index >= x.calls THEN 'no_index' WHEN x.no_good_index > 0 THEN 'bad_index' WHEN x.tmp_disk > 0 THEN 'tmp_disk' WHEN x.sort_merge > 0 THEN 'sort_merge' WHEN 2 * x.lock_t >= x.total_t THEN 'lock_time' WHEN x.examined >= 100 * GREATEST(x.sent, 1) THEN 'reads_far_more' ELSE 'unknown' END AS cause, CASE WHEN CHAR_LENGTH(x.q) <= 120 THEN x.q WHEN LOCATE(' ', REVERSE(LEFT(x.q, 120))) BETWEEN 1 AND 31 THEN CONCAT(LEFT(x.q, 120 - LOCATE(' ', REVERSE(LEFT(x.q, 120)))), ' ...') ELSE CONCAT(LEFT(x.q, 120), ' ...') END AS statement FROM (SELECT d.DIGEST AS digest, d.COUNT_STAR AS calls, d.SUM_TIMER_WAIT AS total_t, d.AVG_TIMER_WAIT / 1000000000 AS mean_ms, 100 * d.SUM_TIMER_WAIT / NULLIF(a.all_t, 0) AS share, d.SUM_NO_INDEX_USED AS no_index, d.SUM_NO_GOOD_INDEX_USED AS no_good_index, d.SUM_CREATED_TMP_DISK_TABLES AS tmp_disk, d.SUM_SORT_MERGE_PASSES AS sort_merge, d.SUM_LOCK_TIME AS lock_t, d.SUM_ROWS_EXAMINED AS examined, d.SUM_ROWS_SENT AS sent, TRIM(REPLACE(REPLACE(REPLACE(REPLACE(d.DIGEST_TEXT, CHAR(10 USING utf8mb4), ' '), CHAR(13 USING utf8mb4), ' '), CHAR(96 USING utf8mb4), ''), '|', CONCAT(CHAR(92 USING utf8mb4), '|'))) AS q FROM performance_schema.events_statements_summary_by_digest d CROSS JOIN (SELECT SUM(t.SUM_TIMER_WAIT) AS all_t FROM performance_schema.events_statements_summary_by_digest t WHERE t.SCHEMA_NAME = '<database>' AND t.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@') a WHERE d.SCHEMA_NAME = '<database>' AND d.DIGEST IS NOT NULL AND d.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@' AND d.COUNT_STAR > 0 AND d.LAST_SEEN >= NOW() - INTERVAL 1 DAY) x WHERE (x.mean_ms >= 1000 AND x.calls >= 50) OR (x.share >= 10 AND x.mean_ms >= 200) ORDER BY x.share DESC LIMIT 10`

A statement is slow when its mean is 1 s or more over 50 calls or more, or when it takes 10% or more
of the database's statement time at a mean of 200 ms or more; only one last seen in the last 24
hours counts. `cause` is the query's, the first that holds:
- `no_index`: half or more of its runs used no index;
- `bad_index`: it used an index that narrowed the rows poorly;
- `tmp_disk`: it created temporary tables on disk;
- `sort_merge`: its sorts spilled to disk (sort merge passes);
- `lock_time`: half or more of its time went to waiting for locks;
- `reads_far_more`: it examined 100 rows or more for each row it returned;
- `unknown`: these counters name no single cause.

Never relabel a row: the cause is the query's judgement, not yours.

For each row:
- the metric `{target, metric: statement_calls, subject: <digest>, value: <calls_n>}`, the
  number as read;
- a note `{target, check: slow_sql, subject: <digest>}`, written every sweep that reads it:
  - `detail`: the statement in backticks; then "calls <calls>, mean <mean>, <share> of statement
    time, since <since>" (the cells as read, `since` from step 1); then the cause and its line
    above;
  - `code`: from its ask (The code agent, in the agent's instructions), or `code agent not asked
    yet (<repo>)` before one; `code not found (repos not set)` without `repos`;
  - `fix`, by cause: `no_index` or `bad_index`: "an index on the columns it filters and joins on";
    `tmp_disk` or `sort_merge`: "narrow the sort or group, or an index that matches its ORDER BY";
    `lock_time`: "shorten the transactions that hold the rows it needs"; `reads_far_more`: "an
    index that narrows what it reads, or page it"; `unknown`: "look at its plan by hand". Then, on every
    cause: "its numbers are totals since the server started, so after the fix is live the finding
    stays open until new calls outweigh the old".
- The code agent is asked about it (`kind: slow_sql`) only when its `slow_sql` line in
  `<bee_metrics>` says `finding open` (it ran again between two sweeps in the last 7 days, and no
  one dismissed it), one statement per ask, the largest share first. A line with no finding state
  (a platform that doesn't give it) or `finding not open`: no ask.

No rows, and the query ran: report `{target, metric: statement_calls, subject: "", value: 0}`, so
the day counts as read and an open `slow_sql` can close. The query failed: neither, and `evidence`
says why. Put no `slow_sql` in `checked`: the platform's rule owns that check.

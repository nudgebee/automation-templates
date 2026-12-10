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
`SELECT @@performance_schema AS performance_schema, (SELECT ENABLED FROM performance_schema.setup_consumers WHERE NAME = 'statements_digest') AS digest_consumer, (SELECT MIN(FIRST_SEEN) FROM performance_schema.events_statements_summary_by_digest WHERE SCHEMA_NAME = '<database>') AS since`

- `performance_schema` 0, or `digest_consumer` not `YES`: not run. No `checked` entry, and
  `evidence` says why. The hygiene sweep's `hygiene_monitoring_off` is the finding when
  `performance_schema` is off.
- Otherwise run step 2.

## 2. Top statements
The ten statements in this database that took the most time since the server started (or the
digest table was last truncated):

`SELECT d.DIGEST AS digest, d.COUNT_STAR AS calls, ROUND(d.SUM_TIMER_WAIT / 1000000000) AS total_ms, ROUND(d.AVG_TIMER_WAIT / 1000000000, 2) AS mean_ms, d.SUM_ROWS_EXAMINED AS rows_examined, d.SUM_ROWS_SENT AS rows_sent, CASE WHEN d.SUM_ROWS_EXAMINED >= 100 * GREATEST(d.SUM_ROWS_SENT, 1) THEN 1 ELSE 0 END AS reads_far_more, ROUND(100 * d.SUM_TIMER_WAIT / NULLIF((SELECT SUM(t.SUM_TIMER_WAIT) FROM performance_schema.events_statements_summary_by_digest t WHERE t.SCHEMA_NAME = '<database>' AND t.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@'), 0), 1) AS percent_of_total, LEFT(REPLACE(d.DIGEST_TEXT, '\n', ' '), 200) AS statement FROM performance_schema.events_statements_summary_by_digest d WHERE d.SCHEMA_NAME = '<database>' AND d.DIGEST_TEXT NOT REGEXP 'performance_schema|information_schema|@@' ORDER BY d.SUM_TIMER_WAIT DESC LIMIT 10`

- `checked`: `{target, check: perf_top_sql}`.
- Rows: one finding, `check: perf_top_sql`, `severity: info`, no `value`. Title "Top statements by
  time since <since>" (the time as read). `since` is the first time the oldest statement still kept
  was seen, so the counters may cover a little more than that; say so in `detail`. `detail` lists each row as read: digest, calls, total
  and mean ms, rows examined and sent, its share of the database's statement time, and the text.
  The text is MySQL's digest, with `?` in place of values. It is the same finding every day, so the
  report channel doesn't repeat it.
- No rows (an idle database): no finding, still `checked`.

Statements that read `performance_schema`, `information_schema` or `@@` settings are left out:
they are the sweeps' own reads, and on a quiet database they would top the list.

A row with `reads_far_more` 1 reads at least 100 rows for each row it returns: say "reads far
more rows than it returns" in its line. That is the query's judgement, not yours.

---
name: hygiene-sqlserver
description: The daily hygiene checks for SQL Server - per database (index advice, duplicate and unused indexes, statistics, Query Store, long transactions, file space) and once per server (log, jobs, tempdb, version store, disks, memory, connections, serious errors, edition). Each check names its catalogue entry, its count query, and its detail query.
---
# SQL Server hygiene

Two kinds of check:
- **Database checks** run on every database, with `target` = the entry's name.
- **Server checks** read the whole server. They run once per server label (preflight step 4), on
  the label's first entry in `databases`, with `target` = the label. A label with a
  `server_label` warning skips them this sweep; its databases' own checks still run.

Every query runs in a database: pass `instance` = the entry's name and `database` = its database
on every call (for a server check, the label's first entry).

Every check that ran goes into `checked` as `{target, check: <name>}`.
- If its count is above 0: one finding.
  - `value` is the count, with the unit given below, unless the check names another column.
  - `detail` lists the top rows of the detail query (at most 20) by name: a Markdown list, one
    item (`- `) per row, one line each, with the row's own numbers. What to do with them goes in the
    finding's `fix` and `fix_code`, not in `detail`.
    Run the detail query for every check that found something. A count with no names is not a
    finding a person can act on.
- If the count is 0: no finding.

| check | runs on | severity | unit |
|---|---|---|---|
| hygiene_monitoring_off | database | warning | settings |
| index_unused | database | info | objects |
| index_duplicate | database | warning | objects |
| index_advice | database | info | objects |
| hygiene_stats | database | info | objects |
| hygiene_long_tx | database | critical | sessions |
| hygiene_file_space | database | warning | files |
| hygiene_log_space | server | critical | databases |
| hygiene_agent_jobs | server | warning | jobs |
| hygiene_tempdb | server | warning | files |
| hygiene_version_store | server | warning | megabytes |
| hygiene_storage | server | warning (critical below 5% free) | volumes |
| hygiene_memory_pressure | server | warning | percent |
| hygiene_connections | server | from the query | percent |
| sql_errors | server | from the query | — |
| hygiene_edition_evidence | server | info | — |

## hygiene_monitoring_off
`SELECT CASE WHEN actual_state_desc = 'READ_WRITE' THEN 0 ELSE 1 END AS n, actual_state_desc FROM sys.database_query_store_options`

Fix: `ALTER DATABASE ... SET QUERY_STORE = ON (OPERATION_MODE = READ_WRITE)`. Without it,
regressions and plan changes can't be seen.

## index_advice
The indexes SQL Server's optimizer asked for while it compiled this database's queries, merged
with the indexes the tables already have, and the queries each would help. They replace the
plain missing-index list of earlier versions.
- Count: `SELECT COUNT(*) AS n, CAST(SERVERPROPERTY('ProductMajorVersion') AS int) AS major, CAST(SERVERPROPERTY('EngineEdition') AS int) AS engine_edition FROM sys.dm_db_missing_index_group_stats s JOIN sys.dm_db_missing_index_groups g ON g.index_group_handle = s.group_handle JOIN sys.dm_db_missing_index_details d ON d.index_handle = g.index_handle WHERE d.database_id = DB_ID() AND s.avg_user_impact > 50 AND s.user_seeks + s.user_scans > 100`
- When `n` is above 0, in one turn:
  - the advice: `WITH c AS (SELECT TOP 5 g.index_group_handle AS group_handle, d.index_handle, d.object_id, d.equality_columns, d.inequality_columns, d.included_columns, s.avg_user_impact, s.user_seeks + s.user_scans AS uses FROM sys.dm_db_missing_index_group_stats s JOIN sys.dm_db_missing_index_groups g ON g.index_group_handle = s.group_handle JOIN sys.dm_db_missing_index_details d ON d.index_handle = g.index_handle WHERE d.database_id = DB_ID() AND s.avg_user_impact > 50 AND s.user_seeks + s.user_scans > 100 ORDER BY s.avg_user_impact * (s.user_seeks + s.user_scans) DESC), mc AS (SELECT c.index_handle, m.column_id, m.column_usage FROM c CROSS APPLY sys.dm_db_missing_index_columns(c.index_handle) m), e AS (SELECT c.index_handle, i.index_id, i.name, ROW_NUMBER() OVER (PARTITION BY c.index_handle ORDER BY COALESCE(u.user_seeks + u.user_scans + u.user_lookups, 0) DESC, i.index_id) AS rn FROM c JOIN sys.indexes i ON i.object_id = c.object_id AND i.type = 2 AND i.is_unique = 0 AND i.is_disabled = 0 AND i.is_hypothetical = 0 AND i.has_filter = 0 LEFT JOIN sys.dm_db_index_usage_stats u ON u.database_id = DB_ID() AND u.object_id = i.object_id AND u.index_id = i.index_id WHERE EXISTS (SELECT 1 FROM mc WHERE mc.index_handle = c.index_handle AND mc.column_usage = 'EQUALITY') AND NOT EXISTS (SELECT 1 FROM mc WHERE mc.index_handle = c.index_handle AND mc.column_usage = 'EQUALITY' AND NOT EXISTS (SELECT 1 FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.column_id = mc.column_id AND ic.is_included_column = 0 AND ic.key_ordinal BETWEEN 1 AND (SELECT COUNT(*) FROM mc m2 WHERE m2.index_handle = c.index_handle AND m2.column_usage = 'EQUALITY'))) AND NOT EXISTS (SELECT 1 FROM mc WHERE mc.index_handle = c.index_handle AND mc.column_usage = 'INEQUALITY' AND NOT EXISTS (SELECT 1 FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.column_id = mc.column_id AND ic.is_included_column = 0 AND ic.key_ordinal > 0))) SELECT c.group_handle, OBJECT_SCHEMA_NAME(c.object_id) + '.' + OBJECT_NAME(c.object_id) AS table_name, c.equality_columns, c.inequality_columns, c.included_columns, CAST(c.avg_user_impact AS float) AS impact_percent, c.uses, e.name AS extend_index, (SELECT STRING_AGG(CONCAT(QUOTENAME(col.name), CASE WHEN ic.is_descending_key = 1 THEN ' DESC' ELSE '' END), ', ') WITHIN GROUP (ORDER BY ic.key_ordinal) FROM sys.index_columns ic JOIN sys.columns col ON col.object_id = ic.object_id AND col.column_id = ic.column_id WHERE ic.object_id = c.object_id AND ic.index_id = e.index_id AND ic.is_included_column = 0 AND ic.key_ordinal > 0) AS extend_index_keys, (SELECT STRING_AGG(QUOTENAME(col.name), ', ') FROM sys.index_columns ic JOIN sys.columns col ON col.object_id = ic.object_id AND col.column_id = ic.column_id WHERE ic.object_id = c.object_id AND ic.index_id = e.index_id AND ic.is_included_column = 1) AS extend_index_include, (SELECT STRING_AGG(QUOTENAME(col.name), ', ') FROM mc JOIN sys.columns col ON col.object_id = c.object_id AND col.column_id = mc.column_id WHERE mc.index_handle = c.index_handle AND mc.column_usage = 'INCLUDE' AND NOT EXISTS (SELECT 1 FROM sys.index_columns ic WHERE ic.object_id = c.object_id AND ic.index_id = e.index_id AND ic.column_id = mc.column_id)) AS extend_add_include, (SELECT CAST(SUM(ps.used_page_count) / 128.0 AS float) FROM sys.dm_db_partition_stats ps WHERE ps.object_id = c.object_id AND ps.index_id = e.index_id) AS extend_index_mb, (SELECT SUM(ps.row_count) FROM sys.dm_db_partition_stats ps WHERE ps.object_id = c.object_id AND ps.index_id IN (0, 1)) AS table_rows, (SELECT CAST(SUM(ps.used_page_count) / 128.0 AS float) FROM sys.dm_db_partition_stats ps WHERE ps.object_id = c.object_id AND ps.index_id IN (0, 1)) AS table_mb, (SELECT COALESCE(SUM(u.user_updates), 0) FROM sys.dm_db_index_usage_stats u WHERE u.database_id = DB_ID() AND u.object_id = c.object_id AND u.index_id IN (0, 1)) AS table_writes, (SELECT DATEDIFF(day, sqlserver_start_time, SYSDATETIME()) FROM sys.dm_os_sys_info) AS days_since_restart FROM c LEFT JOIN e ON e.index_handle = c.index_handle AND e.rn = 1 ORDER BY c.avg_user_impact * c.uses DESC`
  - the queries behind it, only when `major` is 15 or more (SQL Server 2019 added the view) or
    `engine_edition` is 5 or 8 (Azure SQL, which reports major 12 but has it):
    `WITH c AS (SELECT TOP 5 g.index_group_handle AS group_handle FROM sys.dm_db_missing_index_group_stats s JOIN sys.dm_db_missing_index_groups g ON g.index_group_handle = s.group_handle JOIN sys.dm_db_missing_index_details d ON d.index_handle = g.index_handle WHERE d.database_id = DB_ID() AND s.avg_user_impact > 50 AND s.user_seeks + s.user_scans > 100 ORDER BY s.avg_user_impact * (s.user_seeks + s.user_scans) DESC), p AS (SELECT q.group_handle, q.query_hash, q.last_sql_handle, q.last_statement_start_offset, q.last_statement_end_offset, q.avg_user_impact, SUM(q.user_seeks + q.user_scans) OVER (PARTITION BY q.group_handle, q.query_hash) AS uses, ROW_NUMBER() OVER (PARTITION BY q.group_handle, q.query_hash ORDER BY q.user_seeks + q.user_scans DESC) AS plan_rn FROM sys.dm_db_missing_index_group_stats_query q WHERE q.group_handle IN (SELECT group_handle FROM c)), x AS (SELECT p.*, ROW_NUMBER() OVER (PARTITION BY p.group_handle ORDER BY p.uses DESC) AS rn FROM p WHERE p.plan_rn = 1) SELECT x.group_handle, CONVERT(varchar(20), x.query_hash, 1) AS query_hash, x.uses, CAST(x.avg_user_impact AS float) AS impact_percent, COALESCE(LEFT(REPLACE(REPLACE(SUBSTRING(t.text, x.last_statement_start_offset / 2 + 1, (CASE WHEN x.last_statement_end_offset = -1 THEN DATALENGTH(t.text) ELSE x.last_statement_end_offset END - x.last_statement_start_offset) / 2 + 1), CHAR(13), ' '), CHAR(10), ' '), 200), (SELECT TOP 1 LEFT(REPLACE(REPLACE(qt.query_sql_text, CHAR(13), ' '), CHAR(10), ' '), 200) FROM sys.query_store_query qq JOIN sys.query_store_query_text qt ON qt.query_text_id = qq.query_text_id WHERE qq.query_hash = x.query_hash ORDER BY qq.last_execution_time DESC)) AS statement FROM x OUTER APPLY sys.dm_exec_sql_text(x.last_sql_handle) t WHERE x.rn <= 3 ORDER BY x.group_handle, x.rn`
    Before 2019, say "queries not named (SQL Server 2019 or later names them)" in each advice.
- `value` is `n`. `detail`: one list item per advice row (at most 5, in the order returned), one
  line: the table, **Extend** `<extend_index>` or **New**, `impact_percent`% estimated gain over
  `uses` asks, the table's `table_rows` rows and `table_mb` MB, unverified. The statements go in
  `fix_code`, one per line, in the same order; the queries each helps (`query_hash`, `uses`,
  `statement`) and the write cost go in the finding's `evidence`, one claim each. Never in `detail`.
  The advice per row:
  - **Extend** when `extend_index` is set (never a unique index): for a person to review,
    `CREATE INDEX <extend_index> ON <table> (<extend_index_keys>) INCLUDE (<extend_index_include>, <extend_add_include>) WITH (DROP_EXISTING = ON)`,
    keeping every column it has. Its size now is `extend_index_mb` MB. When `extend_add_include` is empty, the index already covers
    the request, most likely because it was created after SQL Server recorded the request (it keeps
    them until it restarts): nothing to create, say so.
  - **New** otherwise: `CREATE INDEX [IX_<table>_<columns>] ON <table_name> (<equality_columns>, <inequality_columns>) INCLUDE (<included_columns>)`
    for a person to review, never as listed without that review. In the name, `<table>` is the
    table without its schema and `<columns>` the equality columns' names without brackets, joined
    by `_`: `CREATE INDEX [IX_orders_customer_id] ON shop.orders ([customer_id], [created_at])`.
    Leave out `INCLUDE (...)` when `included_columns` is empty. It would be at most the table's
    size: `table_mb` MB for `table_rows` rows.
  - Either way: the estimated gain (`impact_percent`, SQL Server's estimate) and how often the
    optimizer asked (`uses`); the queries it helps (`query_hash`, `uses`, `statement`); and its
    write cost: the table took `table_writes` writes in the `days_since_restart` days since the
    server started, and each of them would also update this index.
  - Mark every advice **unverified**: it is SQL Server's own estimate, and SQL Server can't test
    an index without creating it.
- Severity info.

## index_duplicate
Two indexes are duplicates when the key columns (in order and direction), the included columns
and the filter are all the same. In each group the query names the one to keep, in this order: the
clustered index, the primary key, a unique constraint, a unique index, the most read, the oldest.
An index that backs a primary key or unique constraint, or that a foreign key references, is
never one to drop (a group where every index is like that isn't counted).
- Count: `WITH ix AS (SELECT i.object_id, i.index_id, i.name, i.type, CONCAT((SELECT STRING_AGG(CONCAT(ic.column_id, CASE WHEN ic.is_descending_key = 1 THEN 'd' ELSE '' END), ',') WITHIN GROUP (ORDER BY ic.key_ordinal) FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0 AND ic.key_ordinal > 0), '|', (SELECT STRING_AGG(CAST(ic.column_id AS varchar(10)), ',') WITHIN GROUP (ORDER BY ic.column_id) FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1), '|', COALESCE(i.filter_definition, '')) AS sig, CASE WHEN i.type = 1 THEN 5 WHEN i.is_primary_key = 1 THEN 4 WHEN i.is_unique_constraint = 1 THEN 3 WHEN i.is_unique = 1 THEN 2 ELSE 1 END AS kind_rank, CASE WHEN i.type = 1 OR i.is_primary_key = 1 OR i.is_unique_constraint = 1 OR EXISTS (SELECT 1 FROM sys.foreign_keys fk WHERE fk.referenced_object_id = i.object_id AND fk.key_index_id = i.index_id) THEN 1 ELSE 0 END AS protected, COALESCE(u.user_seeks + u.user_scans + u.user_lookups, 0) AS reads, COALESCE(u.user_updates, 0) AS writes FROM sys.indexes i JOIN sys.objects o ON o.object_id = i.object_id LEFT JOIN sys.dm_db_index_usage_stats u ON u.database_id = DB_ID() AND u.object_id = i.object_id AND u.index_id = i.index_id WHERE o.is_ms_shipped = 0 AND o.type = 'U' AND SCHEMA_NAME(o.schema_id) <> 'cdc' AND o.name <> 'sysdiagrams' AND i.type IN (1, 2) AND i.is_disabled = 0 AND i.is_hypothetical = 0), r AS (SELECT ix.*, ROW_NUMBER() OVER (PARTITION BY object_id, sig ORDER BY kind_rank DESC, reads DESC, index_id) AS rn, FIRST_VALUE(name) OVER (PARTITION BY object_id, sig ORDER BY kind_rank DESC, reads DESC, index_id) AS keep_index FROM ix) SELECT COUNT(*) AS n FROM r WHERE rn > 1 AND protected = 0`
- Detail: `WITH ix AS (SELECT i.object_id, i.index_id, i.name, i.type, CONCAT((SELECT STRING_AGG(CONCAT(ic.column_id, CASE WHEN ic.is_descending_key = 1 THEN 'd' ELSE '' END), ',') WITHIN GROUP (ORDER BY ic.key_ordinal) FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0 AND ic.key_ordinal > 0), '|', (SELECT STRING_AGG(CAST(ic.column_id AS varchar(10)), ',') WITHIN GROUP (ORDER BY ic.column_id) FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1), '|', COALESCE(i.filter_definition, '')) AS sig, CASE WHEN i.type = 1 THEN 5 WHEN i.is_primary_key = 1 THEN 4 WHEN i.is_unique_constraint = 1 THEN 3 WHEN i.is_unique = 1 THEN 2 ELSE 1 END AS kind_rank, CASE WHEN i.type = 1 OR i.is_primary_key = 1 OR i.is_unique_constraint = 1 OR EXISTS (SELECT 1 FROM sys.foreign_keys fk WHERE fk.referenced_object_id = i.object_id AND fk.key_index_id = i.index_id) THEN 1 ELSE 0 END AS protected, COALESCE(u.user_seeks + u.user_scans + u.user_lookups, 0) AS reads, COALESCE(u.user_updates, 0) AS writes FROM sys.indexes i JOIN sys.objects o ON o.object_id = i.object_id LEFT JOIN sys.dm_db_index_usage_stats u ON u.database_id = DB_ID() AND u.object_id = i.object_id AND u.index_id = i.index_id WHERE o.is_ms_shipped = 0 AND o.type = 'U' AND SCHEMA_NAME(o.schema_id) <> 'cdc' AND o.name <> 'sysdiagrams' AND i.type IN (1, 2) AND i.is_disabled = 0 AND i.is_hypothetical = 0), r AS (SELECT ix.*, ROW_NUMBER() OVER (PARTITION BY object_id, sig ORDER BY kind_rank DESC, reads DESC, index_id) AS rn, FIRST_VALUE(name) OVER (PARTITION BY object_id, sig ORDER BY kind_rank DESC, reads DESC, index_id) AS keep_index FROM ix) SELECT TOP 20 OBJECT_SCHEMA_NAME(object_id) + '.' + OBJECT_NAME(object_id) AS table_name, name AS drop_index, keep_index, reads, writes, (SELECT CAST(SUM(ps.used_page_count) / 128.0 AS float) FROM sys.dm_db_partition_stats ps WHERE ps.object_id = r.object_id AND ps.index_id = r.index_id) AS size_mb FROM r WHERE rn > 1 AND protected = 0 ORDER BY writes DESC`
- `value` is the count. `detail`: per row, "drop `drop_index` (duplicates `keep_index`)", with its
  reads, writes and size as read.

Fix: before dropping, check that no `INDEX(...)` hint in the code and no forced Query Store plan
names it, then `DROP INDEX <drop_index> ON <table_name>`.

## index_unused
Nonclustered indexes no query has read since the server started.
- First: `SELECT DATEDIFF(day, sqlserver_start_time, SYSDATETIME()) AS up_days FROM sys.dm_os_sys_info`.
  Below 14, the counters are too young: don't judge this check (it is not run).
- Count: `SELECT COUNT(*) AS n FROM sys.indexes i JOIN sys.objects o ON o.object_id = i.object_id LEFT JOIN sys.dm_db_index_usage_stats u ON u.object_id = i.object_id AND u.index_id = i.index_id AND u.database_id = DB_ID() WHERE o.is_ms_shipped = 0 AND o.type = 'U' AND SCHEMA_NAME(o.schema_id) <> 'cdc' AND i.type_desc = 'NONCLUSTERED' AND i.is_primary_key = 0 AND i.is_unique = 0 AND i.is_disabled = 0 AND i.is_hypothetical = 0 AND COALESCE(u.user_seeks + u.user_scans + u.user_lookups, 0) = 0 AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys fk WHERE fk.parent_object_id = i.object_id AND NOT EXISTS (SELECT 1 FROM sys.foreign_key_columns fkc WHERE fkc.constraint_object_id = fk.object_id AND NOT EXISTS (SELECT 1 FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.column_id = fkc.parent_column_id AND ic.is_included_column = 0 AND ic.key_ordinal BETWEEN 1 AND (SELECT COUNT(*) FROM sys.foreign_key_columns c2 WHERE c2.constraint_object_id = fk.object_id))))`
- Detail: `SELECT TOP 20 OBJECT_SCHEMA_NAME(i.object_id) AS schema_name, o.name AS table_name, i.name AS index_name, COALESCE(u.user_updates, 0) AS writes, (SELECT CAST(SUM(ps.used_page_count) / 128.0 AS float) FROM sys.dm_db_partition_stats ps WHERE ps.object_id = i.object_id AND ps.index_id = i.index_id) AS size_mb FROM sys.indexes i JOIN sys.objects o ON o.object_id = i.object_id LEFT JOIN sys.dm_db_index_usage_stats u ON u.object_id = i.object_id AND u.index_id = i.index_id AND u.database_id = DB_ID() WHERE o.is_ms_shipped = 0 AND o.type = 'U' AND SCHEMA_NAME(o.schema_id) <> 'cdc' AND i.type_desc = 'NONCLUSTERED' AND i.is_primary_key = 0 AND i.is_unique = 0 AND i.is_disabled = 0 AND i.is_hypothetical = 0 AND COALESCE(u.user_seeks + u.user_scans + u.user_lookups, 0) = 0 AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys fk WHERE fk.parent_object_id = i.object_id AND NOT EXISTS (SELECT 1 FROM sys.foreign_key_columns fkc WHERE fkc.constraint_object_id = fk.object_id AND NOT EXISTS (SELECT 1 FROM sys.index_columns ic WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.column_id = fkc.parent_column_id AND ic.is_included_column = 0 AND ic.key_ordinal BETWEEN 1 AND (SELECT COUNT(*) FROM sys.foreign_key_columns c2 WHERE c2.constraint_object_id = fk.object_id)))) ORDER BY writes DESC`
- Never listed: primary keys, unique indexes, disabled indexes, and an index whose leading key
  columns are a foreign key's columns (dropping it slows deletes and updates on the parent
  table, which no read count shows).
- `detail`: per row, the index with the writes it still costs and its size, as read.

Fix: confirm no monthly job or report uses it (the counters start over when the server
restarts), then drop it.

## hygiene_stats
- Count: `SELECT COUNT(*) AS n FROM sys.stats st JOIN sys.objects o ON o.object_id = st.object_id CROSS APPLY sys.dm_db_stats_properties(st.object_id, st.stats_id) p WHERE o.is_ms_shipped = 0 AND p.rows > 10000 AND p.modification_counter > 0.2 * p.rows`
- Detail: the same, selecting `TOP 20 o.name AS table_name, st.name AS stats_name, p.rows, p.modification_counter, p.last_updated`, ordered by `p.modification_counter DESC`.

Fix: `UPDATE STATISTICS` on the table, or schedule it.

## hygiene_log_space
One query covers every database, tempdb included:
`SELECT COUNT(*) AS n FROM sys.dm_os_performance_counters WHERE counter_name = 'Percent Log Used' AND instance_name NOT IN ('_Total', 'mssqlsystemresource') AND cntr_value > 80`

Detail: `SELECT instance_name AS db, cntr_value AS percent_log_used FROM sys.dm_os_performance_counters WHERE counter_name = 'Percent Log Used' AND instance_name NOT IN ('_Total', 'mssqlsystemresource') AND cntr_value > 80`

Fix: find what holds the log (`log_reuse_wait_desc` in `sys.databases`): an open transaction,
replication, or a missing log backup.

## hygiene_long_tx
Transactions open over 10 minutes in this database. A transaction counts under the database its
session is in, and under each database it touched; not under the server's other databases.
- Count: `SELECT COUNT(*) AS n FROM sys.dm_tran_active_transactions t JOIN sys.dm_tran_session_transactions s ON s.transaction_id = t.transaction_id JOIN sys.dm_exec_sessions es ON es.session_id = s.session_id WHERE t.transaction_begin_time < DATEADD(minute, -10, SYSDATETIME()) AND (es.database_id = DB_ID() OR EXISTS (SELECT 1 FROM sys.dm_tran_database_transactions dt WHERE dt.transaction_id = t.transaction_id AND dt.database_id = DB_ID()))`
- Detail: the same, selecting `TOP 20 s.session_id, t.transaction_begin_time, es.login_name, es.host_name, es.program_name`, ordered by `t.transaction_begin_time`.

Fix: have the owning client commit or end it. Old transactions hold locks and log.

This is one look a day. The `sqlserver_blocking_long_running_watch` template looks every five
minutes, for long requests too, and raises an event while it lasts.

## hygiene_agent_jobs
First: `SELECT CAST(SERVERPROPERTY('EngineEdition') AS int) AS engine_edition`. 4 is Express, which
has no SQL Server Agent, so no job can fail: the check ran and found nothing (it goes into
`checked`, with no finding and no msdb read). Say "Express: no SQL Server Agent" in `evidence`.

Otherwise: `SELECT COUNT(DISTINCT h.job_id) AS n FROM msdb.dbo.sysjobhistory h WHERE h.step_id = 0 AND h.run_status = 0 AND h.run_date >= CONVERT(int, CONVERT(char(8), DATEADD(day, -1, GETDATE()), 112))` (jobs, not runs)
(Since yesterday's date, so at most 48 hours. Don't use `msdb.dbo.agent_datetime`: RDS denies EXECUTE on it.)

Detail: the failed jobs' names (join `msdb.dbo.sysjobs`), `TOP 20`.

If msdb can't be read, the check is not run. Give the error in `evidence`, and don't guess why.
On RDS the job history can stay closed even with `SQLAgentReaderRole`.

## hygiene_file_space
This database's data and log files that used 90% of what they can grow to: a capped
`max_size`, or their size when autogrowth is off. Files that can still grow fill the disk
instead: that is hygiene_storage.
- Count: `SELECT COUNT(*) AS n FROM sys.database_files WHERE (max_size > 0 AND FILEPROPERTY(name, 'SpaceUsed') >= 0.9 * max_size) OR (growth = 0 AND FILEPROPERTY(name, 'SpaceUsed') >= 0.9 * size)`
- Detail: `SELECT TOP 20 name AS file_name, type_desc, size / 128 AS size_mb, FILEPROPERTY(name, 'SpaceUsed') / 128 AS used_mb, CASE WHEN max_size = -1 THEN NULL ELSE max_size / 128 END AS max_mb, growth FROM sys.database_files WHERE (max_size > 0 AND FILEPROPERTY(name, 'SpaceUsed') >= 0.9 * max_size) OR (growth = 0 AND FILEPROPERTY(name, 'SpaceUsed') >= 0.9 * size)`

Fix: raise the cap (`ALTER DATABASE ... MODIFY FILE (NAME = ..., MAXSIZE = ...)`) or turn
autogrowth on. For a log file, first find what holds it (hygiene_log_space).

## hygiene_tempdb (server)
tempdb data files that used 90% of what they can grow to (a capped max size, or their size when
autogrowth is off). A full tempdb fails every query that sorts, hashes or uses a temp table. Its
log is in hygiene_log_space; files that can still grow fill the disk instead (hygiene_storage).
- Count: `SELECT COUNT(*) AS n FROM tempdb.sys.dm_db_file_space_usage u JOIN tempdb.sys.database_files f ON f.file_id = u.file_id WHERE u.database_id = 2 AND ((f.max_size > 0 AND u.allocated_extent_page_count >= 0.9 * f.max_size) OR (f.growth = 0 AND u.allocated_extent_page_count >= 0.9 * u.total_page_count))`
- Detail: every tempdb data file, with what holds its space: `SELECT f.name AS file_name, u.total_page_count / 128 AS size_mb, u.allocated_extent_page_count / 128 AS used_mb, CASE WHEN f.max_size = -1 THEN NULL ELSE f.max_size / 128 END AS max_mb, f.growth, u.version_store_reserved_page_count / 128 AS version_store_mb, u.user_object_reserved_page_count / 128 AS user_objects_mb, u.internal_object_reserved_page_count / 128 AS internal_objects_mb FROM tempdb.sys.dm_db_file_space_usage u JOIN tempdb.sys.database_files f ON f.file_id = u.file_id WHERE u.database_id = 2`

Fix, by what holds the space: the version store is hygiene_version_store; user objects are temp
tables a session keeps; internal objects are the sorts and hashes of large queries
(`sys.dm_db_session_space_usage` names the sessions). Then raise the cap.

## hygiene_version_store (server)
The version store holds at least 1 GB and half of tempdb's used space. It keeps row versions
for snapshot isolation, RCSI, online index builds and triggers, and it is cleaned only behind the
oldest transaction that may still need them: one long transaction lets it grow until tempdb or
the disk is full.
- Count: `SELECT CASE WHEN SUM(version_store_reserved_page_count) / 128 >= 1024 AND SUM(version_store_reserved_page_count) >= 0.5 * SUM(allocated_extent_page_count) THEN 1 ELSE 0 END AS n, SUM(version_store_reserved_page_count) / 128 AS version_store_mb FROM tempdb.sys.dm_db_file_space_usage WHERE database_id = 2`
- `value` is `version_store_mb`.
- Detail, both:
  - the databases whose versions it holds: `SELECT TOP 10 DB_NAME(database_id) AS db, reserved_space_kb / 1024 AS reserved_mb FROM sys.dm_tran_version_store_space_usage ORDER BY reserved_space_kb DESC`
    (SQL Server 2016 SP2 and later; on older servers leave it out);
  - the oldest snapshot transactions: `SELECT TOP 5 a.session_id, a.elapsed_time_seconds, s.login_name, s.host_name, s.program_name FROM sys.dm_tran_active_snapshot_database_transactions a JOIN sys.dm_exec_sessions s ON s.session_id = a.session_id ORDER BY a.elapsed_time_seconds DESC`.

Fix: have the oldest transaction's client commit or end it. A report that runs for hours under
RCSI belongs on a replica.

## hygiene_storage (server)
The disks that hold any of the server's database files (every database, tempdb included) with
less than 15% free. On RDS that is the instance's storage, and a full volume stops every
database on it.
- Count: `SELECT COUNT(*) AS n, COALESCE(SUM(CASE WHEN v.available_bytes < 0.05 * v.total_bytes THEN 1 ELSE 0 END), 0) AS critical FROM (SELECT vs.volume_mount_point, MAX(vs.total_bytes) AS total_bytes, MIN(vs.available_bytes) AS available_bytes, COUNT(*) AS files FROM sys.dm_io_virtual_file_stats(NULL, NULL) f CROSS APPLY sys.dm_os_volume_stats(f.database_id, f.file_id) vs GROUP BY vs.volume_mount_point) v WHERE v.available_bytes < 0.15 * v.total_bytes`
- Severity `critical` when `critical` is above 0, else `warning`.
- Detail: every volume: `SELECT v.volume_mount_point, CAST(ROUND(v.total_bytes / 1073741824.0, 1) AS float) AS total_gb, CAST(ROUND(v.available_bytes / 1073741824.0, 1) AS float) AS free_gb, CAST(ROUND(100.0 * v.available_bytes / v.total_bytes, 1) AS float) AS free_percent, v.files FROM (SELECT vs.volume_mount_point, MAX(vs.total_bytes) AS total_bytes, MIN(vs.available_bytes) AS available_bytes, COUNT(*) AS files FROM sys.dm_io_virtual_file_stats(NULL, NULL) f CROSS APPLY sys.dm_os_volume_stats(f.database_id, f.file_id) vs GROUP BY vs.volume_mount_point) v`
- On RDS, also read whether storage autoscaling is on:
  `aws_execute` `aws rds describe-db-instances --db-instance-identifier <label> --query 'DBInstances[0].{AllocatedGB:AllocatedStorage,MaxAllocatedGB:MaxAllocatedStorage}'`
  (the label is the instance identifier, as Setup says). When one of the label's databases has an
  `aws:` entry in `resources`, use its instance in place of the label, its `account`, and
  `--region <region>`, and skip this read when that entry failed cloud-rds's entry check;
  otherwise the install's own account, as before. `MaxAllocatedGB` above `AllocatedGB`
  means RDS grows the volume by itself up to it: say so in `detail`; the finding stays. If the
  call fails, leave it out.

Fix: find what grew (hygiene_file_space, hygiene_tempdb, the log in hygiene_log_space), then add
storage or turn storage autoscaling on.

## hygiene_memory_pressure (server)
SQL Server is short of memory: queries waited for memory (`RESOURCE_SEMAPHORE` to run,
`RESOURCE_SEMAPHORE_QUERY_COMPILE` to compile) for at least 10% of the server's wait time since it
started, a query is waiting for a grant now, or SQL Server's process is told physical memory is
low. The waits are filtered as in the performance sweep.
- Count: `WITH w AS (SELECT wait_type, wait_time_ms FROM sys.dm_os_wait_stats WHERE wait_time_ms > 0 AND wait_type NOT LIKE 'SLEEP[_]%' AND wait_type NOT LIKE 'BROKER[_]%' AND wait_type NOT LIKE 'XE[_]%' AND wait_type NOT LIKE 'QDS[_]%' AND wait_type NOT LIKE 'FT[_]IFTS%' AND wait_type NOT LIKE 'PARALLEL[_]REDO%' AND wait_type NOT LIKE 'DBMIRROR%' AND wait_type NOT LIKE 'SQLTRACE[_]%' AND wait_type NOT LIKE 'WAIT[_]XTP%' AND wait_type NOT LIKE 'PWAIT[_]%' AND wait_type NOT IN ('CHECKPOINT_QUEUE','CHKPT','CLR_AUTO_EVENT','CLR_MANUAL_EVENT','CLR_SEMAPHORE','CXCONSUMER','DIRTY_PAGE_POLL','DISPATCHER_QUEUE_SEMAPHORE','EXECSYNC','FSAGENT','HADR_CLUSAPI_CALL','HADR_FILESTREAM_IOMGR_IOCOMPLETION','HADR_LOGCAPTURE_WAIT','HADR_NOTIFICATION_DEQUEUE','HADR_TIMER_TASK','HADR_WORK_QUEUE','KSOURCE_WAKEUP','LAZYWRITER_SLEEP','LOGMGR_QUEUE','MEMORY_ALLOCATION_EXT','ONDEMAND_TASK_QUEUE','PREEMPTIVE_OS_FLUSHFILEBUFFERS','PREEMPTIVE_XE_GETTARGETSTATE','PVS_PREALLOCATE','REDO_THREAD_PENDING_WORK','REQUEST_FOR_DEADLOCK_SEARCH','RESOURCE_QUEUE','SERVER_IDLE_CHECK','SNI_HTTP_ACCEPT','SOS_WORK_DISPATCHER','SP_SERVER_DIAGNOSTICS_SLEEP','VDI_CLIENT_OTHER','WAIT_FOR_RESULTS','WAITFOR','WAITFOR_TASKSHUTDOWN')) SELECT CASE WHEN g.pending > 0 OR m.low = 1 OR s.pct >= 10 THEN 1 ELSE 0 END AS n, s.pct AS semaphore_percent, g.pending AS grants_pending, m.low AS physical_memory_low, m.in_use_mb, i.target_mb, i.physical_mb FROM (SELECT CAST(ROUND(100.0 * SUM(CASE WHEN wait_type IN ('RESOURCE_SEMAPHORE', 'RESOURCE_SEMAPHORE_QUERY_COMPILE') THEN wait_time_ms ELSE 0 END) / NULLIF(SUM(wait_time_ms), 0), 1) AS float) AS pct FROM w) s CROSS JOIN (SELECT COUNT(*) AS pending FROM sys.dm_exec_query_memory_grants WHERE grant_time IS NULL) g CROSS JOIN (SELECT CAST(process_physical_memory_low AS int) AS low, physical_memory_in_use_kb / 1024 AS in_use_mb FROM sys.dm_os_process_memory) m CROSS JOIN (SELECT committed_target_kb / 1024 AS target_mb, physical_memory_kb / 1024 AS physical_mb FROM sys.dm_os_sys_info) i`
- `value` is `semaphore_percent`. `detail` gives the other columns as read: queries waiting
  now, physical memory low, and SQL Server's memory in use, its target, and the server's memory,
  in MB.
- Detail, when `grants_pending` is above 0, the queries waiting: `SELECT TOP 10 g.session_id, g.requested_memory_kb / 1024 AS requested_mb, g.wait_time_ms, DB_NAME(r.database_id) AS db, LEFT(REPLACE(REPLACE(COALESCE(t.text, ''), CHAR(13), ' '), CHAR(10), ' '), 200) AS statement FROM sys.dm_exec_query_memory_grants g LEFT JOIN sys.dm_exec_requests r ON r.session_id = g.session_id OUTER APPLY sys.dm_exec_sql_text(g.sql_handle) t WHERE g.grant_time IS NULL ORDER BY g.wait_time_ms DESC`

Fix: a bigger instance class, or `max server memory` if it is set low; then the queries that ask
for large grants (missing indexes, bad row estimates: the performance sweep's top queries).

## hygiene_connections (server)
How full the server's connection limit is at sweep time: user sessions against the `user
connections` setting. The query works out the percent and the severity; never work them out
yourself.

`SELECT c.connections, c.max_connections, CASE WHEN COALESCE(c.max_connections, 0) = 0 THEN NULL ELSE CAST(ROUND(100.0 * c.connections / c.max_connections, 1) AS float) END AS [percent], CASE WHEN COALESCE(c.max_connections, 0) = 0 THEN 'no_limit' WHEN c.connections * 100 >= 95 * c.max_connections THEN 'critical' WHEN c.connections * 100 >= 80 * c.max_connections THEN 'warning' ELSE 'ok' END AS severity FROM (SELECT (SELECT COUNT(*) FROM sys.dm_exec_sessions WHERE is_user_process = 1) AS connections, (SELECT CAST(value_in_use AS int) FROM sys.configurations WHERE name = 'user connections') AS max_connections) c`

- `checked` whatever the severity.
- `severity` `no_limit` (`user connections` is 0, the default: SQL Server takes up to 32767): no
  finding, and `evidence` says no limit is set.
- `ok`: no finding.
- `warning` or `critical`: one finding with that severity, title "Connections at <percent>% of the
  limit" (the percent as read), `value` `percent`, `unit` percent. `detail`: the sessions and the
  limit as read, and that this is a reading at sweep time.

Fix: find who holds the sessions (`sys.dm_exec_sessions` by `program_name` and `host_name`), then
fix the application's connection pooling or raise `user connections` (on RDS through the
parameter group).

## sql_errors (server)
Serious errors in the last 24 hours, from SQL Server's own `system_health` session (on by
default, RDS included): I/O corruption (823, 824), a scheduler that stopped yielding, memory
errors (701, 802, 8645, 8651, 17803), and any other error of severity 21 or more. Severity 20
alone is left out: it ends only one session, and a client dropping its connection (4014) would
flood it. The query groups and counts; never count or classify rows yourself.

The event file, SQL Server 2017 and later (`<day_ago_utc>` from preflight):

`WITH f AS (SELECT object_name, timestamp_utc, event_data FROM sys.fn_xe_file_target_read_file('system_health*.xel', NULL, NULL, NULL)), ev AS (SELECT f.object_name, f.timestamp_utc, x.e.value('(event/data[@name="error_number"]/value)[1]', 'int') AS err, x.e.value('(event/data[@name="severity"]/value)[1]', 'int') AS sev, LEFT(x.e.value('(event/data[@name="message"]/value)[1]', 'nvarchar(max)'), 200) AS message FROM f CROSS APPLY (SELECT CAST(f.event_data AS xml) AS e) x WHERE f.object_name IN ('error_reported', 'scheduler_monitor_non_yielding_ring_buffer_recorded') AND f.timestamp_utc >= '<day_ago_utc>'), o AS (SELECT MIN(timestamp_utc) AS oldest_utc FROM f), y AS (SELECT timestamp_utc, message, CASE WHEN object_name <> 'error_reported' THEN 'scheduler' WHEN err IN (823, 824) THEN 'io_corruption' WHEN err IN (701, 802, 8645, 8651, 17803) THEN 'memory' WHEN sev >= 21 THEN 'fatal_other' END AS class FROM ev), g AS (SELECT class, COUNT(*) AS n, MIN(timestamp_utc) AS first_utc, MAX(timestamp_utc) AS last_utc, MAX(message) AS message, CASE WHEN class IN ('io_corruption', 'scheduler') THEN 'critical' ELSE 'warning' END AS severity FROM y WHERE class IS NOT NULL GROUP BY class) SELECT g.class, g.n, g.first_utc, g.last_utc, g.message, g.severity, CASE WHEN SUM(CASE WHEN g.severity = 'critical' THEN 1 ELSE 0 END) OVER () > 0 THEN 'critical' WHEN COUNT(g.class) OVER () > 0 THEN 'warning' END AS worst, o.oldest_utc FROM o LEFT JOIN g ON 1 = 1 OPTION (MAX_GRANT_PERCENT = 1)`

The event file can't be read (older versions, or no file target): the ring buffer, same columns:

`WITH rb AS (SELECT CAST(t.target_data AS xml) AS d FROM sys.dm_xe_session_targets t JOIN sys.dm_xe_sessions s ON s.address = t.event_session_address WHERE s.name = 'system_health' AND t.target_name = 'ring_buffer'), all_ev AS (SELECT n.x.value('@name', 'varchar(80)') AS object_name, n.x.value('@timestamp', 'datetime2') AS timestamp_utc, n.x.value('(data[@name="error_number"]/value)[1]', 'int') AS err, n.x.value('(data[@name="severity"]/value)[1]', 'int') AS sev, LEFT(n.x.value('(data[@name="message"]/value)[1]', 'nvarchar(max)'), 200) AS message FROM rb CROSS APPLY rb.d.nodes('RingBufferTarget/event') n(x)), o AS (SELECT MIN(timestamp_utc) AS oldest_utc FROM all_ev), y AS (SELECT timestamp_utc, message, CASE WHEN object_name = 'scheduler_monitor_non_yielding_ring_buffer_recorded' THEN 'scheduler' WHEN object_name <> 'error_reported' THEN NULL WHEN err IN (823, 824) THEN 'io_corruption' WHEN err IN (701, 802, 8645, 8651, 17803) THEN 'memory' WHEN sev >= 21 THEN 'fatal_other' END AS class FROM all_ev WHERE timestamp_utc >= '<day_ago_utc>'), g AS (SELECT class, COUNT(*) AS n, MIN(timestamp_utc) AS first_utc, MAX(timestamp_utc) AS last_utc, MAX(message) AS message, CASE WHEN class IN ('io_corruption', 'scheduler') THEN 'critical' ELSE 'warning' END AS severity FROM y WHERE class IS NOT NULL GROUP BY class) SELECT g.class, g.n, g.first_utc, g.last_utc, g.message, g.severity, CASE WHEN SUM(CASE WHEN g.severity = 'critical' THEN 1 ELSE 0 END) OVER () > 0 THEN 'critical' WHEN COUNT(g.class) OVER () > 0 THEN 'warning' END AS worst, o.oldest_utc FROM o LEFT JOIN g ON 1 = 1 OPTION (MAX_GRANT_PERCENT = 1)`

- Neither query readable: `SELECT CAST(SERVERPROPERTY('EngineEdition') AS int) AS engine_edition`.
  5 is Azure SQL Database, which has no `system_health` to read: the check does not apply there,
  so it goes into `checked` with no finding, and `evidence` says "Azure SQL Database: no
  system_health". Otherwise not run (neither `checked` nor a finding), and `evidence` says why,
  as the deadlocks skill does (the login, or `system_health` not running).
- The query answered: `checked`, and `evidence` says "system_health holds events since
  `oldest_utc`". On a busy server that can be less than 24 hours: say so; it is still checked.
- One row with `class` empty: nothing found.
- Rows with a `class`: ONE finding, `severity` = `worst`, `next: ticket` (as every warning or
  critical hygiene finding), title "<classes, comma-separated> in system_health", no `value`. `detail`: one line per row,
  as read: class, `n` times, first and last time, and the message with any IP address or host
  name replaced by `<host>`.

Fix, per class found:
- `io_corruption`: run `DBCC CHECKDB` on the database the message names in a quiet window, and
  check the storage (on RDS, the instance's events and a support case); restore from a backup if
  CHECKDB reports corruption.
- `scheduler`: a scheduler stopped yielding (a long CPU-bound task, a hung I/O or a driver): look
  for a memory dump and the error log around that time; open a support case if it repeats.
- `memory`: SQL Server ran out of memory for a request: see hygiene_memory_pressure and the
  queries with large grants; a bigger instance class or `max server memory`.
- `fatal_other`: read the message; a severity 21 to 25 error is a database or server fault, not
  an application one.

## hygiene_edition_evidence (server)
Facts for a review of Enterprise against Standard, on Enterprise edition only (not Developer).
Evidence, not advice: no recommendation and no saving. Pricing is the platform's.
- Count and the server's facts: `SELECT CASE WHEN SERVERPROPERTY('EngineEdition') = 3 AND CAST(SERVERPROPERTY('Edition') AS nvarchar(128)) NOT LIKE 'Developer%' THEN 1 ELSE 0 END AS n, CAST(SERVERPROPERTY('Edition') AS nvarchar(128)) AS edition, CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(32)) AS version, i.cpu_count AS logical_cpus, i.hyperthread_ratio, i.socket_count, CASE WHEN CAST(SERVERPROPERTY('ProductMajorVersion') AS int) >= 17 THEN 32 ELSE 24 END AS standard_max_cores, CAST(ROUND(i.physical_memory_kb / 1048576.0, 1) AS float) AS memory_gb, CAST(ROUND(i.committed_target_kb / 1048576.0, 1) AS float) AS target_gb, CASE WHEN CAST(SERVERPROPERTY('ProductMajorVersion') AS int) >= 17 THEN 256 ELSE 128 END AS standard_max_memory_gb, (SELECT CAST(is_enabled AS int) FROM sys.resource_governor_configuration) AS resource_governor_on, (SELECT COUNT(*) FROM sys.dm_resource_governor_resource_pools WHERE pool_id > 2) AS user_pools, CASE WHEN CAST(SERVERPROPERTY('ProductMajorVersion') AS int) >= 17 THEN 0 ELSE 1 END AS resource_governor_enterprise_only FROM sys.dm_os_sys_info i`
  (`socket_count` needs SQL Server 2016 SP2 or later; on older servers the query fails and the
  check is not run.)
- When `n` is 1, also:
  - the server's databases: `SELECT name FROM sys.databases WHERE database_id > 4 AND name <> 'rdsadmin'`;
  - in every database with this label (that entry's `instance` and `database`): `SELECT feature_name, CASE WHEN feature_name IN ('Partitioning', 'Compression', 'ColumnStoreIndex', 'InMemoryOLTP', 'ChangeCapture', 'MultipleFSContainers') AND (CAST(SERVERPROPERTY('ProductMajorVersion') AS int) > 13 OR (CAST(SERVERPROPERTY('ProductMajorVersion') AS int) = 13 AND CAST(SERVERPROPERTY('ProductBuild') AS int) >= 4001)) THEN 1 WHEN feature_name IN ('TransparentDatabaseEncryption', 'TransparentDataEncryption') AND CAST(SERVERPROPERTY('ProductMajorVersion') AS int) >= 15 THEN 1 ELSE 0 END AS allowed_on_standard FROM sys.dm_db_persisted_sku_features`.
- One finding, no `value` and no `unit`, title "Enterprise edition: facts for a Standard review".
  `detail`, as read:
  - logical CPUs (`logical_cpus`, `hyperthread_ratio` per core, `socket_count`) next to
    Standard's limit, the lesser of 4 sockets or `standard_max_cores` cores;
  - the server's memory and SQL Server's target next to Standard's `standard_max_memory_gb` GB
    buffer pool;
  - Resource Governor on and its own pools, marked "Enterprise only" when
    `resource_governor_enterprise_only` is 1. `resource_governor_on` empty means the login can't
    read it (VIEW ANY DEFINITION): say so;
  - each database's persisted features with `allowed_on_standard` as the query returned it, or
    "none". Databases in the server's list that are not in `databases` were not read: name them.
- What the task agent can't see, named once: whether jobs or the application rely on Enterprise-only
  behaviour such as online index rebuilds or readable secondaries.

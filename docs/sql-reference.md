# SQL Reference

- **DDL**: `CREATE/DROP TABLE`, `ALTER TABLE ADD COLUMN / RENAME TO`, `CREATE/DROP [UNIQUE] INDEX`
- **DML**: `INSERT ... VALUES (...), (...) [RETURNING]`, `UPDATE ... [RETURNING]`, `DELETE ... [RETURNING]`
- **Queries**: `SELECT [DISTINCT]`, `FROM` (tables & subqueries), `INNER/LEFT/RIGHT/FULL/CROSS JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT/OFFSET`
- **Set ops**: `UNION [ALL]`, `INTERSECT [ALL]`, `EXCEPT [ALL]`
- **Predicates**: `= != <> < <= > >=`, `AND OR NOT`, `IS [NOT] NULL`, `[NOT] IN`, `[NOT] BETWEEN`, `[NOT] LIKE/ILIKE`, `EXISTS`
- **Expressions**: `CASE WHEN`, `CAST`, scalar/aggregate functions, `?` & `:name` params
- **Transactions**: `BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`, `ROLLBACK TO`, `RELEASE`
- **Inspection**: `EXPLAIN`, `PRAGMA tables`, `PRAGMA indexes`

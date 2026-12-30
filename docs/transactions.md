# Transactions & Savepoints

`TransactionManager` snapshots table schemas, auto-increment counters, rows, and secondary indexes on `BEGIN` and `SAVEPOINT`.

- `ROLLBACK` restores the full transaction base snapshot.
- `ROLLBACK TO SAVEPOINT <name>` rewinds to that savepoint without ending the outer transaction.
- `RELEASE SAVEPOINT <name>` discards a savepoint while keeping current changes.

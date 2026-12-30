# chronosql

A zero-dependency embedded SQL database engine written in pure Python.

## Features

- **SQL Lexer & Recursive-Descent Parser**: Full DDL, DML (`RETURNING`), `SELECT`, `JOIN`s (`INNER`/`LEFT`/`RIGHT`/`FULL`/`CROSS`), `GROUP BY`/`HAVING`, `UNION`/`INTERSECT`/`EXCEPT`, subqueries, `CASE WHEN`, `CAST`, `EXPLAIN`, and `PRAGMA`.
- **Sorted Indexes & Query Planner**: Automatic `PRIMARY KEY`/`UNIQUE` indexes, secondary indexes, exact/range/prefix lookups, and index-hint selection.
- **Transactions**: Snapshot-based `BEGIN`, `COMMIT`, `ROLLBACK`, and nested `SAVEPOINT`/`RELEASE`.
- **Atomic Persistence**: Save and restore complete database snapshots with index reconstruction.
- **Rich Output & CLI**: `table`, `markdown`, `csv`, `json`, `jsonl`, `vertical` formatters plus interactive REPL dot-commands.

## Quick Start

```python
from chronosql import Database

db = Database()
db.execute("CREATE TABLE users (id INT PRIMARY KEY AUTO_INCREMENT, name TEXT UNIQUE)")
db.execute("INSERT INTO users (name) VALUES (:name)", {"name": "Ada"})
print(db.execute("SELECT * FROM users").as_dicts())
```

```bash
python3 -m chronosql --db demo.snap -f examples/ecommerce.sql
```

## Testing & Benchmarks

```bash
python3 -m unittest discover -s tests -v
python3 benchmarks/bench_queries.py
```

## Documentation

- [Architecture](docs/architecture.md)
- [SQL Reference](docs/sql-reference.md)
- [CLI Guide](docs/cli-guide.md)
- [Indexing](docs/indexing.md)
- [Transactions](docs/transactions.md)

## License

MIT

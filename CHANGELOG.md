# Changelog

## 1.0.0

### Added
- Zero-dependency SQL lexer, recursive-descent parser, and typed AST.
- Type coercion, 3-valued NULL logic, scalar and aggregate SQL functions.
- Table storage with constraints (`PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `DEFAULT`, `AUTO_INCREMENT`) and atomic JSON snapshots.
- Sorted B-tree-style indexes with exact, range, and prefix scans.
- Transaction manager with `BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`, and `RELEASE`.
- Index-selecting query planner and `EXPLAIN` output formatter.
- Six output formatters (`table`, `markdown`, `csv`, `json`, `jsonl`, `vertical`) and interactive REPL CLI.

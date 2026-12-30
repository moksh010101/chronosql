# Architecture

ChronoSQL is organized as a clean zero-dependency pipeline:

1. **Lexer (`chronosql/lexer.py`)**: positioned tokens, comments, escapes, hex & scientific numbers, `?` / `:name` params.
2. **Parser (`chronosql/parser.py`)**: recursive-descent SQL parser emitting typed immutable AST nodes (`ast_nodes.py`).
3. **Types & Functions (`types.py`, `functions.py`)**: canonical coercion, 3-valued NULL logic, scalar & aggregate functions.
4. **Storage & Indexes (`storage.py`, `indexes.py`)**: schema constraints, sorted O(log n) indexes, atomic JSON snapshots.
5. **Transactions (`transactions.py`)**: snapshot/restore ACID control with nested savepoints.
6. **Planner & Executor (`planner.py`, `executor.py`)**: index-hint optimizer, `EXPLAIN`, joins, grouping, set ops.
7. **API & CLI (`database.py`, `formatters.py`, `cli.py`)**: Python DB API, 6 output modes, dot-command REPL.

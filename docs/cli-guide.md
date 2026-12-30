# CLI & REPL Guide

```bash
python3 -m chronosql --db app.snap -c "SELECT * FROM users" --format json --timing
python3 -m chronosql --db app.snap -f schema.sql
python3 -m chronosql --db app.snap   # Interactive REPL
```

REPL dot-commands: `.tables`, `.schema`, `.indexes`, `.mode <fmt>`, `.timer`, `.help`, `.quit`.

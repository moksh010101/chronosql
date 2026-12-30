"""Benchmark indexed vs sequential lookups in chronosql."""

from __future__ import annotations

import time
from chronosql.database import Database


def main() -> None:
    n = 2000
    db = Database()
    db.execute("CREATE TABLE users (id INT PRIMARY KEY, email TEXT UNIQUE, score INT)")
    t0 = time.perf_counter()
    db.executemany(
        "INSERT INTO users VALUES (?, ?, ?)",
        [(i, f"user{i}@example.com", i % 100) for i in range(n)],
    )
    t1 = time.perf_counter()
    t2 = time.perf_counter()
    for i in range(0, n, 10):
        db.execute("SELECT id FROM users WHERE email = ?", [f"user{i}@example.com"])
    t3 = time.perf_counter()
    print(f"Bulk insert ({n} rows): {(t1 - t0) * 1000:.1f} ms")
    print(f"Indexed lookups (200 queries): {(t3 - t2) * 1000:.1f} ms")


if __name__ == "__main__":
    main()

# Indexing

`SortedIndex` maintains sorted key buckets mapped to row IDs for O(log n) lookups:

- Equality (`=`) uses `bisect_left` exact lookup.
- Range (`<`, `<=`, `>`, `>=`, `BETWEEN`) slices the sorted key array.
- Prefix scans support string prefix matching.
- `PRIMARY KEY` and `UNIQUE` columns create automatic enforcing indexes.

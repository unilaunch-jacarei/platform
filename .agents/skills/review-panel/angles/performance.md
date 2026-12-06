# Angle: performance

Does the change get slower as the data grows?

Hunt for:

- Queries per row: a field, property, or loop that queries once per item where one query would do.
- Unbounded reads: a list without pagination, a whole table loaded into memory, an import or export that holds the whole file.
- Job fan-out: one job per record where one batch would do.
- Front end: a fetch inside a render loop, an effect that refetches on every render.

Prove a growth with a count at two sizes, such as the queries at 1 row and at 20 rows: a count that grows with the rows is the finding. For a timing, run each side at least five times alternately, report the median and the range, and name what limits the number. A single run is unproven.

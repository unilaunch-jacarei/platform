# Angle: adversary

Break the change. Feed it what its author did not picture, and prove each break with a failing test or a script against the real code.

Learn what the code meets in real use (its callers, its inputs, the data the repo's fixtures and docs describe), then probe:

- Values at and past each bound: empty, null, zero, negative, huge, duplicated, accented or emoji text, whitespace, a date at midnight or across a timezone.
- Payloads a client can send: missing fields, extra fields, wrong types, a stale id, an id that belongs to another owner or tenant.
- Order and repetition: a double submit, a retried job, a state transition out of order, two requests racing on the same row.
- Files and imports: empty rows, odd encodings, formulas, headers the parser does not expect.
- Failure paths: a dependency down or slow, an outside service returning an error, a transaction that rolls back halfway.

Each finding shows the input, the output it produced, and the output the intent requires.

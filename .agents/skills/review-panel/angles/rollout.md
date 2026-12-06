# Angle: rollout

Does the change survive its own deploy?

A deploy is a window where versions overlap: the new schema meets code still running the previous version, queued messages of the old shape meet the new consumer, each deployable meets the other's previous version, and a rollback runs the previous code on the new schema. Learn this repo's deploy order (what migrates when, which images roll separately, what consumes queues) from its deploy config, its decision records, and its review notes. A break a decision record accepts is not a finding.

Hunt for:

- **Previous code on the new schema**: a dropped or renamed column, a new required column without a database default, a new constraint the previous code violates.
- **Migrations**: data migrations over a whole table, a migration with no way back, locks on large tables, a migration that fails on production data the fixtures lack.
- **Message skew**: a job renamed or its arguments changed while messages of the old shape wait in the queue.
- **Contract skew**: the previous client against the new API, and the new client against the previous API.

Prove a schema break by running the previous code on the new schema: build a test database at the head's schema and keep it, run the base's tests that touch the changed models against it from a worktree at the base SHA, and show the failure. Then rerun those base tests on a fresh database to prove they pass on the base schema, so the head's schema caused the failure. Remove the base worktree when done.

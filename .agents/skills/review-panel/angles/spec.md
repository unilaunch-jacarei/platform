# Angle: spec

Does the change do what its work item, spec, or plan asked, no less and no more?

Read the work item the way the repo's tracker docs say, its acceptance criteria included, and the spec files your kickoff names. Then hunt for:

- **Missing or partial**: a criterion with no code, or code that covers only some of its cases.
- **Wrong**: a criterion that looks implemented, where the behavior differs from what it says.
- **Unasked**: behavior in the diff that no criterion asks for.

`rule` evidence, the quoted criterion beside the quoted hunk, counts for missing and unasked. A wrong finding needs a run: a test or request that shows the behavior beside the criterion it breaks.

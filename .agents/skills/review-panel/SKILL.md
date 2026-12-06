---
name: review-panel
description: "Review a diff with a panel of parallel agents, one per angle, keeping only the findings a run proves. Use to review a branch, a PR, or work in progress, and in place of `code-review` wherever a skill calls it."
---

# Review panel

One review pass, wide instead of deep: each panelist attacks the change from one angle in its own sandbox, and a finding survives only when its command reproduces. Report the findings. Leave fixing to the caller.

The skill names concepts; the repo supplies the specifics. Its agent instructions (`CLAUDE.md`, `AGENTS.md`) and the docs they point to say how it runs checks, where its work items live, how it deploys, and anything it adds for this review. Each panelist digs those out for its own angle.

`<skill>` below is the absolute path of this file's folder.

## Angles

| Angle          | Runs when the diff                                                                                            |
| -------------- | ------------------------------------------------------------------------------------------------------------- |
| `spec`         | has a work item, spec, or plan behind it                                                                      |
| `standards`    | always                                                                                                        |
| `adversary`    | changes behavior                                                                                              |
| `blast-radius` | changes or deletes something other code names: a symbol, field, route, message, template, or schema           |
| `rollout`      | changes what persists or crosses a process boundary: a schema, migration, queued job, API contract, or config |
| `security`     | touches a trust boundary: outside input, auth, rendering, files, outbound messages, logs, or secrets          |
| `tests`        | changes production code                                                                                       |
| `simplicity`   | adds code                                                                                                     |
| `performance`  | touches data access, a loop over records, job fan-out, startup, or a list the user scrolls                    |
| `user`         | changes what a person sees, receives, or can do                                                               |

Each angle's brief is `<skill>/angles/<angle>.md`. Every panelist also reads `<skill>/panelist.md`, the rules they share.

## Steps

1. **Pin the scope.** The scope is what the user names. Otherwise it is the merge-base of `HEAD` with the branch the work merges into (the PR target, else the integration branch the repo's instructions name) through the working tree. Record the base SHA, the head SHA, and `git log --oneline <base>..HEAD`. Stop when the diff is empty.
2. **State the intent.** Read the work item behind the change, the way the repo's tracker docs say to fetch it, plus the commit subjects and the PR description. Write the intent in at most three sentences: what a user can do after the change that they could not before. Ask the user only when no source states it.
3. **Seat the panel.** Pick every angle whose row matches the diff. Record each skipped angle with the reason.
4. **Prepare.** Read how the repo runs its checks. Start the services they need and install missing dependencies, noting what you started. Create one sandbox per seated angle except `user`, from the reviewed checkout: `<skill>/sandbox.sh add <angle>` prints its path. Then isolate each sandbox: find the mutable state its checks share with the checkout and with each other (a test database, ports, a container project, a lock) and give each sandbox its own, the way the repo's review notes say. State you cannot isolate means the angles that need it run one at a time.
5. **Dispatch.** Spawn every seated angle in one message, each as a fresh `general-purpose` agent. The kickoff starts with `Read <skill>/panelist.md, then <skill>/angles/<angle>.md, before anything else.`, then gives the base and head SHAs, the intent, the work item and spec paths, the repo docs that say how to run checks, and the sandbox path (for `user`, the reviewed checkout's path).
6. **Verify.** For each `run` finding, rerun its command from its sandbox. Keep the finding when the output shows the failure and the failure breaks the intent. For each `rule` finding, open the rule and the hunk, and keep it when the rule says what the finding claims. Merge findings that share a root cause and list every angle that found it. Every finding ends kept or dropped with a reason.
7. **Clean up.** Run `<skill>/sandbox.sh remove-all` from the reviewed checkout, and undo what step 4 isolated or started, keeping data volumes. The `user` evidence folder stays.

## Report

- **Intent**: the restatement.
- **Panel**: a table with one row per angle: seated or skipped (with why), kept findings, dropped findings, and for `user` its verdict.
- **Findings**: blockers first, then majors, then minors. Each with an id (`P1`, `P2`, …), the title, `file:line`, the angles that found it, the command and the lines of output that show the failure, and the output the intent requires.
- **Dropped**: per angle, the count and why.
- **Cleared**: the facts panelists proved safe, one line each, so the reader sees what the panel covered.

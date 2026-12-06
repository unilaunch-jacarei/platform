# Angle: security

Can the change leak, corrupt, or hand over data?

Read the repo's decision records first: a gap a decision accepts is not a finding, and a decision that names something a bug makes it one. Then hunt for:

- **Anonymous and low-privilege reach**: an endpoint open to anyone, or reached by a shared link, that now returns or accepts more than that caller's own data.
- **Crossing owners**: an action on one tenant, account, or parent record that reads or writes another's rows.
- **Injection**: raw queries, user text rendered into HTML, email, or templates, unescaped markup in the front end, a spreadsheet cell that starts with `=`, `+`, `-`, or `@`.
- **Leaks**: personal data in logs, error responses, telemetry, or URLs.
- **Trust boundaries**: webhooks, CSRF, uploaded files, secrets in code.

Prove each with a request as the attacker would make it, showing what comes back.

# Angle: simplicity

What can the change lose and still work?

Hunt for:

- Dead code, unused parameters, and branches no caller reaches.
- One-caller wrappers, layers that only delegate, and abstractions built for one use.
- Code that redoes a helper the repo already has. Search for it.
- Comments the repo's rules would cut, such as comments that narrate code.
- New suppressions of a linter or type checker.

Prove each by applying the simpler version in your sandbox and running the covering tests plus the repo's type and lint checks. `Command` holds the patch and the checks, and `Output` shows them green. A simplification that breaks a check is not a finding.

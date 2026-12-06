# Angle: standards

Does the change follow this repo's written standards?

Sources: the repo's agent instructions, its glossary, its decision records, the skills those instructions assign to the touched areas, and any other doc in the repo that says how code is written. Skip whatever the repo's linters, formatters, and type checkers already enforce. Cite the doc and the rule for each finding.

`rule` evidence counts here: the quoted rule beside the quoted hunk.

On top of the docs, carry this smell baseline. A written standard overrides it, and every smell is a `minor` judgement call ("possible Feature Envy"):

- **Mysterious Name**: a name that hides what the thing does or holds. Rename it.
- **Duplicated Code**: the same logic shape in two hunks or files. Extract it.
- **Feature Envy**: a function that reaches into another object's data more than its own. Move it.
- **Data Clumps**: fields or params that always travel together. Bundle them into a type.
- **Primitive Obsession**: a string or number standing in for a domain concept. Give it a type.
- **Repeated Switches**: the same branching on the same type in several places. Use one map or polymorphism.
- **Shotgun Surgery**: one logical change scattered across many files. Gather it.
- **Divergent Change**: one module edited for unrelated reasons. Split it.
- **Speculative Generality**: hooks or parameters for needs the spec lacks. Inline them.
- **Message Chains**: long `a.b().c().d()` walks. Hide the walk behind one method.
- **Middle Man**: a function that only delegates. Call the target.
- **Refused Bequest**: a subclass that overrides most of what it inherits. Use composition.

# Angle: tests

Would the tests catch it if the change broke?

For each hunk of production code in the diff:

1. Mutate it in your sandbox: flip a condition, drop a line, return early, swap an argument.
2. Run the tests that cover it, narrowed to their paths.
3. Revert the file with `git checkout -- <file>`, and reapply the scope's uncommitted change when the file had one.

A mutation that leaves every test green is a finding: `Command` holds the mutation as a `sed` or patch plus the test command, and `Output` shows the green run. Mutations that turned a test red go under **Cleared**.

Also report a test that asserts how the code works instead of what its users see (mocks of internal calls, private attributes), and a screen change with no end-to-end journey where the repo keeps them. Those count with `rule` evidence, citing the test.

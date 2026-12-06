# Sandboxes

A sandbox is a detached worktree of the reviewed checkout, carrying its uncommitted changes, untracked files included. Every step below uses only `git` and your file tools, so it works the same in any shell and on any OS. Write every path in full: a relative path given to `git -C` resolves from that folder, not from yours.

- `<checkout>`: the reviewed checkout's root, from `git rev-parse --show-toplevel` run inside it.
- `<root>`: `<tmp>/review-panel/<slug>`, where `<tmp>` is the system's temp folder and `<slug>` is the name of the `<checkout>` folder.

## Create one for `<angle>`

1. Set `<path>` to `<root>/<angle>`. When it already exists, remove all sandboxes first.
2. Create `<root>` if it is missing, then run `git -C <checkout> worktree add --detach <path> HEAD`.
3. Run `git -C <checkout> diff HEAD --binary --output=<root>/<angle>.patch`. When the file is not empty, run `git -C <path> apply <root>/<angle>.patch`. Delete the file.
4. List the untracked files with `git -C <checkout> ls-files --others --exclude-standard`, and copy each one from `<checkout>` to the same relative path under `<path>`, creating its folders.

## Remove all

For each folder under `<root>`, run `git -C <checkout> worktree remove --force <folder>`. Then delete `<root>` and run `git -C <checkout> worktree prune`.

# Executor Report

## Start state
- Branch: `<branch>`
- HEAD: `<commit>`
- Pre-existing dirty/untracked paths: `<list or none>`

## Files changed
(One line per file; put a note in parentheses at the end of the line, not after a colon. Check this file with `agentledger report check --file <this file>`.)
- created: `<path>`
- modified: `<path>`
- deleted: `<path>`
- renamed: `<old_path> => <new_path>`

## Commands run
(Run each command and every test through `python -m agentledger run <TASK-ID> --actor <NAME> -- <command>` and end its line with the run id it prints. Start the line with the exact command. A line without a run id stays unverified.)
- `<command>` => exit `<code>` [run-NNNN]

## Tests
- `<command>` => `<summary line>` [run-NNNN]

## Deviations
- `<none or description>`

## Not verified / not done
- `<items>`

## Unfinished work
- `<none or items>`

## Confirmation
I did not stage, commit, push, switch branches, or modify any pre-existing dirty or protected file.

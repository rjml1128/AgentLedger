# Executor Prompt Boilerplate

Task ID: `<TASK-ID>`

## Git and Path Rules
- Read-only Git only (`status`, `log`, `diff`, `rev-parse`, `rev-list`, `branch`, `worktree list`).
- Forbidden: `git add`, `commit`, `push`, `merge`, `rebase`, `reset`, `checkout/switch`, `stash`, `clean`, branch/tag/worktree changes, or any `.git` modification (except `python -m agentledger ...` writing to `.git/agentledger`).
- Allowed paths: `<ALLOWED_PATHS>`
- Protected paths: `<PROTECTED_PATHS>` (and all pre-existing dirty/untracked files).

## Start and Stop Rules
1. Run `python -m agentledger task show <TASK-ID>` first.
2. Check `git status --porcelain=v2 --branch`. Stop and report without editing if branch, HEAD, or dirty/untracked state differs from expectations, or if allowed paths overlap pre-existing dirty files.

## Recording Commands
- Run tests and every other command you cite as evidence through `python -m agentledger run <TASK-ID> --actor <YOUR-NAME> -- <command> [args]` (options go before `--`). It prints the command's output and a line `[agentledger] run-NNNN recorded`.
- In the report, start the line with the exact command and end it with that id, for example `- python -m unittest discover -s tests => OK [run-0001]`. `verify` checks the id against the recorded run: the command, the exit code, and whether the workspace changed after the run. A line without a run id stays unverified. A wrong id or a claim that contradicts the run counts against the task.
- Run the tests again after your last edit, so the cited run covers the final workspace state.

## End and Report Rules
- Before finishing, run `python -m agentledger snapshot --task <TASK-ID> --label end`, then `python -m agentledger diff <TASK-ID>` (add `--base <BASE-BRANCH>` if you committed). It is read-only for the repository and captures new files too.
- Report using the exact sections in `EXECUTOR_REPORT.md`:
  `## Start state`, `## Files changed` (`- created|modified|deleted: path`, `- renamed: old => new`), `## Commands run` (`- <command> => exit <code> [run-NNNN]`), `## Tests` (`- <command> => <summary line> [run-NNNN]`), `## Deviations`, `## Not verified / not done`, `## Unfinished work`, `## Confirmation` (Git-rules statement, only if true).
- The Files section must be headed exactly `## Files changed`, one line per file, with any note in parentheses at the end (`- modified: path (why)`, not `- path: why`). Other headings or colon notes are not parsed: every changed file then counts as unreported. List every run id the tool printed, including retries, and say why a retry happened. Check the file with `python -m agentledger report check --file <REPORT>` before importing it.

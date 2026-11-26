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

## End and Report Rules
- Before finishing, run `python -m agentledger snapshot --task <TASK-ID> --label end`.
- Report using the exact sections in `EXECUTOR_REPORT.md`:
  `## Start state`, `## Files changed` (`- created|modified|deleted: path`, `- renamed: old => new`), `## Commands run` (`- <command> => exit <code>`), `## Tests` (`- <command> => <summary line>`), `## Deviations`, `## Not verified / not done`, `## Unfinished work`, `## Confirmation` (Git-rules statement, only if true).

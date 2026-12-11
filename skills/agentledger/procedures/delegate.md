# Procedure: delegate

1. Investigate the relevant code and requirements when the orchestrator has access. Otherwise state the access limitation and request evidence.
2. Define one bounded outcome. Split work only when dependencies or risk make a single task unsafe.
3. Record objective, context, allowed paths, excluded paths, baseline commit/workspace observation, constraints, acceptance criteria, edge cases, and verification plan.
4. Write a self-contained executor prompt with repository safety rules and required report format.
5. Preserve the exact prompt actually sent. A drafted prompt is not proof of dispatch.
6. Record dispatch state as confirmed, not dispatched, or uncertain. Never infer that the executor started merely because a prompt was prepared.
7. Request a baseline observation before implementation and an end observation after implementation when Git capability exists.
8. Have the executor capture the diff after its end snapshot (`agentledger diff TASK-ID`, with `--base main` if it committed). Write down owner decisions that shape the task as notes (`task note TASK-ID --kind decision`).
9. Require the executor to report files changed, commands run, test results, evidence, deviations, limitations, and unfinished work.

## Cold start: a project with no rules, no task list and no README

The built-in guide prints this procedure and the rest of the workflow for any chat that can run a command: `python -m agentledger guide orchestrator`. Before writing a prompt, ask the owner these questions (at most two messages):

1. What should exist when this is done? Ask for one sentence the owner would recognise as finished.
2. What must not change?
3. Which files or folders may be touched (the allowed paths)?
4. What must the executor never read or touch (for example .env files, secrets, drafts)? Write it down as an explicit off-limits list.
5. Which exact commands must pass (the required checks)? If there are no tests, which build or smoke command stands in, or say plainly that none exists.
6. Does CI exist, and how will its result reach the ledger (the owner records it with task close --ci)?
7. How will the owner check the result by hand: what will he look at, and what does a good result look like?
8. What is the owner's operating system and shell? The command syntax depends on it (PowerShell and bash differ).
9. Who commits and pushes: the owner, or the executor? (The executor must not unless the owner says so.)
10. Which executor will run the prompt, and how is it started?
11. Where do the project's standing rules live, or should they be created? (agentledger rules set NAME records the file names.)

If the owner does not know an answer, propose a default after reading the repository, label it "proposal" in the task, and ask once. Keep the scope as small as the answers allow. Create the task once with `task new` (one `--allowed` list, then each `--check`), deliver the prompt as a file, then record the prompt and the dispatch.

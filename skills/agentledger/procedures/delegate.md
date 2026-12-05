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

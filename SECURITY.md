# Security policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately, using GitHub's "Report a vulnerability" button on the Security tab of this repository. Do not open a public issue with the details. If that button is not available, open a public issue that says only that you have a security report and how you would like to be contacted, without technical details.

You should get a first answer within a few days. This is a small project maintained by one person, so there is no service level commitment.

## What counts

AgentLedger reads Git repositories and writes records into the `.git` directory. Things worth reporting include: a way to make it write outside the store directory, to run commands the user did not ask for, to read files it should not, or to leak content that its documented privacy defaults promise to hide (see `docs/LIMITS.md`).

## What does not

The records are plain files and are **not tamper-proof**, by design: anyone who can write to the store can edit it. The tool is also **not a secret scanner**; prompts, reports and recorded command output can contain sensitive text, and reviewing them before sharing is the user's job. These are documented limits, not vulnerabilities.

## Supported versions

Only the latest release.

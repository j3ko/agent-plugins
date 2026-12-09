# Project setup text

This file is the single source of truth for the text that the bootstrap skill
installs. The README section "Project setup" must have the same words. A test
compares the two files.

## Marker format

Put each block between these two lines. Each line stands alone.

```
<!-- dev-team:bootstrap start -->
<!-- dev-team:bootstrap end -->
```

- A target file has one block.
- Put one blank line between the start line and the text, and one blank line
  between the text and the end line.
- Write the text as plain paragraphs. Do not use blockquotes.
- Separate the paragraphs with one blank line.

An import file is a `CLAUDE.md` that exists only to import `AGENTS.md`. Its block
has no Load lines. The only content of the block is the line `@AGENTS.md`, with
the same blank lines as in the list above. A symlink cannot hold a marker. Find
a symlink by its target.

A block is well formed if the file has one start line, then one end line, in
that order, with no other marker between them.

## Load lines

Put these two paragraphs in each block, in this order.

In the main session, load `/dev-team:orchestrate` (`$orchestrate` in Codex, `/orchestrate` in Antigravity) before the first edit of each task that ends in a PR. A dev-team role follows its role prompt instead.

Load `/dev-team:writing-for-agents` (`$writing-for-agents` in Codex, `/writing-for-agents` in Antigravity) before you write or edit technical prose: documentation, agent instructions, code comments, commit messages, PR descriptions and issues.

## Wait rule

Put this paragraph after the Load lines in each block that the plan installs:
`AGENTS.md`, `AGENTS.override.md` or `CLAUDE.md`. Add it only if the plan includes
it. An import block keeps only `@AGENTS.md`.

While work runs, the wait costs no model turns, except when a tool time limit returns control. Start the work once. Then wait in one blocking call, or wait for a completion notification from the host. This rule applies to local commands, subagents and external jobs, such as jobs on another host, CI runs and remote queues. If the project has a blocking wait command for the job, use it. Otherwise, run one shell command that checks the job, sleeps a few minutes and repeats until the job ends. If a tool time limit returns control while the work still runs, continue the same wait. When the wait ends, collect the final output and exit status. Confirm that the tool call succeeded before you report a task, wait or notification. Codex: use a background session and `write_stdin` with empty input and `yield_time_ms` 300000 until it exits; use `timeout_ms` for a command whose known run time is shorter than the timeout; use `wait_agent` for a subagent (maximum 3600000 ms). If Codex sends a completion notification, wait for it before checking. Claude Code: in the main session, use Bash `run_in_background` and its exit notification; in a role, use foreground Bash waits with the longest permitted `timeout` (default ceiling 600000 ms, raised by `BASH_MAX_TIMEOUT_MS`), and continue the foreground wait on the same task at the limit; use a blocking Agent call or its completion notification for a native subagent. Antigravity: for `run_command`, set `WaitMsBeforeAsync` up to `10000` ms and wait for the completion notification instead of polling (set `NotificationTimeoutSeconds` for a still-running reminder); for `invoke_subagent`, wait for the completion message from the host; in headless `agy` runs, wait for long work in one blocking shell command before you return.

## Known versions

The text in this file is the current version. When you change the text above,
move the old text here first.

Version 1. The Load lines were these two paragraphs. If the block had the wait rule, it had the same text and the same place as in Version 2:

Load `/dev-team:orchestrate` (`$orchestrate` in Codex) before the first edit of each task that ends in a PR.

Load `/dev-team:writing-for-agents` (`$writing-for-agents` in Codex) before you write or edit technical prose: documentation, agent instructions, code comments, commit messages, PR descriptions and issues.

Version 2. The Load lines were the same as in Version 3. If the block had the wait rule, it put this paragraph only in the file that Codex loaded:

For long-running commands and subagents, start the work once. If Codex sends a completion notification, wait for it before checking. Otherwise, prefer a blocking wait. For background commands, keep the session ID and call `write_stdin` with empty input and the longest supported `yield_time_ms`. For commands that run to completion, set `timeout_ms` long enough to finish. For subagents, use `wait_agent` with a timeout of several minutes. Use the wait tools in place of `sleep` or repeated log reads. Collect the final output and exit status. Confirm that the tool call succeeded before you report a task, wait or notification.

Version 3. The Load lines were these two paragraphs:

In the main session, load `/dev-team:orchestrate` (`$orchestrate` in Codex) before the first edit of each task that ends in a PR. A dev-team role follows its role prompt instead.

Load `/dev-team:writing-for-agents` (`$writing-for-agents` in Codex) before you write or edit technical prose: documentation, agent instructions, code comments, commit messages, PR descriptions and issues.

If the block had the wait rule, it had this paragraph:

While work runs, the wait costs no model turns, except when a tool time limit returns control. Start the work once. Then wait in one blocking call, or wait for a completion notification from the host. This rule applies to local commands, subagents and external jobs, such as jobs on another host, CI runs and remote queues. If the project has a blocking wait command for the job, use it. Otherwise, run one shell command that checks the job, sleeps a few minutes and repeats until the job ends. If a tool time limit returns control while the work still runs, continue the same wait. When the wait ends, collect the final output and exit status. Confirm that the tool call succeeded before you report a task, wait or notification. Codex: use a background session and `write_stdin` with empty input and `yield_time_ms` 300000 until it exits; use `timeout_ms` for a command whose known run time is shorter than the timeout; use `wait_agent` for a subagent (maximum 3600000 ms). If Codex sends a completion notification, wait for it before checking. Claude Code: in the main session, use Bash `run_in_background` and its exit notification; in a role, use foreground Bash waits with the longest permitted `timeout` (default ceiling 600000 ms, raised by `BASH_MAX_TIMEOUT_MS`), and continue the foreground wait on the same task at the limit; use a blocking Agent call or its completion notification for a native subagent.

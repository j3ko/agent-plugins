# Agent Plugins

The shared dev-team prompts are in `shared/dev-team/`. The host metadata is in `adapters/`.
The command `python3 scripts/build.py` generates `plugins/`, `.agents/plugins/marketplace.json`
and `.claude-plugin/marketplace.json`. Edit the sources of these files. Then generate them again.

<!-- dev-team:bootstrap start -->

In the main session, load `/dev-team:orchestrate` (`$orchestrate` in Codex, `/orchestrate` in Antigravity) before the first edit of each task that ends in a PR. A dev-team role follows its role prompt instead.

Load `/dev-team:writing-for-agents` (`$writing-for-agents` in Codex, `/writing-for-agents` in Antigravity) before you write or edit technical prose: documentation, agent instructions, code comments, commit messages, PR descriptions and issues.

While work runs, the wait costs no model turns, except when a tool time limit returns control. Start the work once. Then wait in one blocking call, or wait for a completion notification from the host. This rule applies to local commands, subagents and external jobs, such as jobs on another host, CI runs and remote queues. If the project has a blocking wait command for the job, use it. Otherwise, run one shell command that checks the job, sleeps a few minutes and repeats until the job ends. If a tool time limit returns control while the work still runs, continue the same wait. When the wait ends, collect the final output and exit status. Confirm that the tool call succeeded before you report a task, wait or notification. Codex: use a background session and `write_stdin` with empty input and `yield_time_ms` 300000 until it exits; use `timeout_ms` for a command whose known run time is shorter than the timeout; use `wait_agent` for a subagent (maximum 3600000 ms). If Codex sends a completion notification, wait for it before checking. Claude Code: in the main session, use Bash `run_in_background` and its exit notification; in a role, use foreground Bash waits with the longest permitted `timeout` (default ceiling 600000 ms, raised by `BASH_MAX_TIMEOUT_MS`), and continue the foreground wait on the same task at the limit; use a blocking Agent call or its completion notification for a native subagent. Antigravity: for `run_command`, set `WaitMsBeforeAsync` up to `10000` ms and wait for the completion notification instead of polling (set `NotificationTimeoutSeconds` for a still-running reminder); for `invoke_subagent`, wait for the completion message from the host; in headless `agy` runs, wait for long work in one blocking shell command before you return.

<!-- dev-team:bootstrap end -->

In this repository, technical prose also includes docstrings and error messages.

The `writing-for-agents` and `retro` skills started as copies of upstream text. This
repository does not track that upstream. Thus, the copy exception does not apply to
these skills. When you edit one of these skills, rewrite each paragraph that you change
with the ASD-STE100 rules. Keep the `LICENSE` file of each skill.

Use Python 3.11 or later and the standard library. To validate, run these commands:

```sh
python3 scripts/build.py --check
python3 scripts/check_skill_metadata.py
python3 -m unittest discover -s tests -v
```

Keep each plugin package self-contained. Do not create links that point outside a plugin root.
Make sure that plugin installation does not silently change permissions, authentication,
unrelated agent files or external services. Use temporary project directories to test
installers.

Use signed Conventional Commits, and use `gh` to open each PR. The main session gets an
independent review of each change to agent behavior, with the reviewer role. This
includes a change to a skill, a role prompt, a reference, the role metadata in
`adapters/` or `shared/dev-team/plugin.toml`, or this file.

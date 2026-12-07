## Codex runtime

- The output of one model turn has a limit. Write a large file in parts of about 150 lines. Create the file with the first part. Then add each next part with a separate patch. If your role commits, make a local commit after each step that builds. Thus, a stopped turn loses at most one step.
- Put temporary files in a directory outside the worktree and leave them in place. The command runner refuses `rm -f` and `rm -rf`. On Codex, this rule replaces the rule to delete the temporary files of your run.

## Waiting

- For work that can run longer than a few minutes, start the command as a background session. This includes an external job and a local command with no known end. Use the same method for a check-and-sleep loop. Keep the session ID. Call `write_stdin` with empty input and `yield_time_ms` 300000 until the session exits. Each call can wait at most 300000 ms (5 minutes). A return at this limit keeps the session alive.
- If Codex sends a completion notification, wait for it before checking.
- For a command with a known run time, use `timeout_ms` only when the run time is shorter than the timeout. The tool description says that the one-shot command terminates at the timeout.
- For a subagent, use `wait_agent` with a timeout of several minutes. The maximum is 3600000 ms (1 hour).

# Claude Code runtime

## Waiting

- In the main session, start long work with Bash `run_in_background`. Use this method for a check-and-sleep loop too. Wait for the exit notification.
- In a role, use a foreground Bash call with the longest permitted `timeout`. If the call returns at the limit while the work still runs, make another foreground wait call for the same work. A role can run in print mode (`-p`), where commands stop when the session exits. Keep the role active until its work ends.
- The default Bash `timeout` ceiling is 600000 ms (10 minutes). `BASH_MAX_TIMEOUT_MS` can raise it. At a foreground timeout, Claude Code usually moves the command to the background. Keep its task handle for the next wait call.
- For a native subagent, use the blocking Agent call or its background completion notification.

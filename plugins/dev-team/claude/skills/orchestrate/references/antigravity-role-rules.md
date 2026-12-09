# Antigravity runtime

## Waiting

- For `run_command`, set `WaitMsBeforeAsync` up to `10000` ms and wait for the completion notification instead of polling. Set `NotificationTimeoutSeconds` when you need a reminder that a command still runs.
- For `invoke_subagent`, wait for the completion message from the host.
- In headless `agy` runs, background work stops when the turn ends. Wait for long work in one blocking shell command before you return.

# Role rules

## Waiting

While work runs, the wait costs no model turns, except when a tool time limit returns control. Start the work once. Then wait in one blocking call, or wait for a completion notification from the host. This rule applies to local commands, subagents and external jobs, such as jobs on another host, CI runs and remote queues. If the project has a blocking wait command for the job, use it. Otherwise, run one shell command that checks the job, sleeps a few minutes and repeats until the job ends. If a tool time limit returns control while the work still runs, continue the same wait. When the wait ends, collect the final output and exit status. Confirm that the tool call succeeded before you report a task, wait or notification.

## Codex runtime

- The output of one model turn has a limit. Write a large file in parts of about 150 lines. Create the file with the first part. Then add each next part with a separate patch. If your role commits, make a local commit after each step that builds. Thus, a stopped turn loses at most one step.
- Put temporary files in a directory outside the worktree and leave them in place. The command runner refuses `rm -f` and `rm -rf`. On Codex, this rule replaces the rule to delete the temporary files of your run.

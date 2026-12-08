# Handoff spec template

Fill in every section. "None" is a valid answer. A missing section is not valid. Give paths relative to the repository root, because the implementer works in its own worktree.

In each section of the spec, state the behavior of a source, a library or an API only if you ran it. Otherwise, put the source under "Read". The implementer then finds the behavior. State the contents of a file, such as a config, a fixture or a generated file, only if you read that file in this session. Otherwise, put the file under "Read". The implementer then finds the contents.

For each dispatch, CLI or native, fill "Setup" from `.dev-team.toml` in the main checkout
([project defaults](project-defaults.md#setup)). Use `not set` if the file or table is absent.

```markdown
## Dispatch
- Role: <implementer | researcher | reviewer>
- Host: <claude | codex>
- Model: <resolved host model ID or alias>
- Effort: <resolved supported level>
- Working directory: <absolute assigned worktree path | native Claude role: the Agent tool assigns it>
- Report destination: <final message | absolute path outside the reviewed source tree and outside the dispatch directory>
- Permissions: <authorized project policy/config source, resolved launch settings and hard limits: merge, default-branch pushes, forbidden areas, credentials, deployments, settings and network operations>
- Setup: <the [setup] worktree value of .dev-team.toml | none | not set>

## Goal
<One or two sentences: what this PR does and why. Only one concern.>

## Read
- <path to a design document that the change touches: a decision record, facts file or brief>
- `<source path>`:<start>-<end> | `grep -n '<pattern>' <source path>`: <what to take from it>
  (Name the exact module, its tests and, for a shared fixture file, the entry IDs.
  Do not name a whole package or directory. For a source outside this repository,
  add the commit.)
- (Read nothing else. Do not read whole packages or every decision record.)

## In scope
- `<path>`: <what changes>, at `<function>` / line <n> / `grep -n '<pattern>'`
- `<path to test file>`: <the tests to add>
- If the change alters the signature or behavior of a public item (a function, trait,
  type or command-line interface), list each caller in the workspace, tests included.
  Give the command that found them, such as `grep -rn '<name>'` or a compile of all
  targets after a stub change (`cargo check --workspace --all-targets` for Rust).
  Name each caller that is out of scope on purpose under "Out of scope".
  A caller that depends on changed behavior through test setup or fixtures can show
  only in a test run. The implementer fixes it as a supporting edit.

- For work that can run longer than a few minutes, the spec gives the wait command.
  Choose one form:
  1. The role waits. Give the blocking wait command, or one shell command that
     checks the job, sleeps a few minutes and repeats until the job ends. Give a
     timeout for the wait. Use the host's "Waiting" section to select the tool.
  2. The main session waits. The role starts the work, commits what is ready and
     reports. The main session waits by its own wait rule. Then it launches a new
     role, or resumes the stopped role, to record the result.

## Out of scope
- Name the directories, packages and behaviors that the role must not change,
  including callers that are out of scope. An edit there stays material.
- `<path or area>`: <the reason it is out of scope, if the reason is not clear>

## Decisions already made
- <the choice, and the location of its record if it is durable>
- (Do not decide these again. The implementer role gives the rule for a conflict or a gap: section 3, step 7.)

## Acceptance checks
- <behavior that must hold, as a test name or as a command and its expected output>
- For each fix or new behavior, a test that fails without the change. For each test,
  tell how it distinguishes the new behavior from existing behavior, for example
  existing validation or a default that matches by chance. If you do not, the test
  can pass without the change.
- Fail-without-change check: <the test command and the `--test-path` values for
  `scripts/check_fail_without_change.py` of the orchestrate skill, or
  `none: <reason>`, for example, the PR adds no behavior test>.
- The full project check passes.

## Branch and PR
- Branch: `<type>/<short-description>`
- PR title: `<conventional-commit title>`
- Fix-up round on an existing PR? <no | yes: branch `<name>`, PR #<n>>
- Closes #<n> | none (the issue that this PR completes. This line goes into the PR body
  with the spec. The tracker closes the issue when the PR merges.)
- Attribution: <the commit trailer and PR closing line for this session, copied
  exactly. The implementer possibly cannot see the instructions of the session.>
```

## For a fix-up round

Keep the spec short. Include only these items:

- The Dispatch section.
- The PR number and branch.
- The PR body: tell the implementer to update the body of the named PR. Follow the implementer role prompt, section 6. In "Permissions", allow the project's PR-edit command for this PR only.
- The findings to fix. Copy each finding from the review with its `file:line` and failure scenario.
- The items that the implementer must not change.
- The Fail-without-change check item for the new tests of this round. Repeat the test command and `--test-path` values, or give `none: <reason>`.
- Read: the file sections of the findings and the test modules of the fixes, as `path:start-end`. Then add "(Read nothing else.)".

Do not include a goal or background information.

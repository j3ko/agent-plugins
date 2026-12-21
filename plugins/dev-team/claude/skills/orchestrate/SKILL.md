---
name: orchestrate
description: Run each repository task that ends in a PR, through a spec, an implementer and an independent reviewer. Applies to code, scripts, CI, design documents (decision records, facts files, briefs) and the review of each. Load it before the first edit, also when the prompt or the issue names only one step.
---

# Coordinate the dev team

Keep design decisions in the main session. Keep the conversation with the owner in the main session. Delegate bounded detail work to an implementer, a researcher or a reviewer. Do a trivial edit yourself (see "When the workflow applies"), because each new agent has a cost.

## When the workflow applies

- **Each task that ends in a PR goes through this workflow:** code, scripts, CI, design documents, and the review of each. This applies also when an issue or a prompt names only one step of the task.
- **The author of a change never reviews it.** A reviewer agent does each review that "Review loop" requires, also a review that the project defines, such as a claims review.
- **The one exception is a trivial edit:** a typo, a wording edit with the same meaning, or one configuration value. It changes no behavior and no claim. Write in its PR description that it did not use the workflow. If you are not sure that an edit is trivial, use the workflow.
- **The project instructions can add to this list or remove from it.** Keep those changes in the project.

Before you delegate, read the project instructions and the delegation contract. Use the exact project commands for setup, checks, signing, the tracker and PRs. Read only the decisions and issues that the task touches. Existing authorization from the user stays valid. If the user already authorized the work, do not add a new approval step.

Read the reference for the host that you use:

- [Claude Code](references/claude.md): role names, worktree isolation and model overrides.
- [Codex](references/codex.md): bundled role prompts, native dispatch, explicit worktree assignment and inherited permissions.
- [Antigravity](references/antigravity.md): `/orchestrate` invocation, `agy` plugin layout, native tier limits and CLI dispatch.

## Runtime selection

Before you launch a role, check the main checkout for `.dev-team.toml`. The [project defaults reference](references/project-defaults.md) tells how to find the main checkout. If the file exists, read the reference and the file. Resolve the host, model and effort for that role. Use this order of precedence for each field:

1. The choice of the owner for this task.
2. The session preference of the owner.
3. The project defaults in `.dev-team.toml`.
4. The defaults in the table below.

If no source specifies a host, use the current host. Model names and effort levels are specific to the selected host. If the host changes, discard incompatible model and effort preferences from sources with lower priority. If an explicit selection is not available, ask the owner for an alternative.

| Host | Implementer | Researcher | Reviewer |
|---|---|---|---|
| Claude | sonnet / medium | sonnet / medium | opus / high |
| Codex | gpt-6.1-sol / medium | gpt-6-luna / high | gpt-6.1-sol / high |
| Antigravity | gemini-4-neon / medium | gemini-4-carbon / high | gemini-4-neon / high |

Example: "For this session, research with Codex Luna and implement with Claude Sonnet. For this task, review with Codex Sol at high effort."

Keep session preferences in the conversation. Save them persistently only if the owner asks. Before dispatch, state the resolved host, model and effort. Put these values in the handoff.

For native agents, use the spawn controls of the host to pass the model and effort. If the selections change, use a new agent. A Codex model override needs a new context, not a full-history fork. On paths that use named roles, custom role settings can prevent the requested selection. The tool interface can also prevent it. If this occurs, report the limit before dispatch. Do not silently inherit a different model.

For a different host or a separate CLI session, read [cross-host handoffs](references/cross-host.md). This reference gives role transfer, the working directory, runtime arguments, project permission settings and report collection.

## Handoffs

Before implementation starts, settle material design choices. Record durable choices where the project keeps its decisions. Give each agent one concern.

For implementation, use the [spec template](references/spec-template.md). Include the exact files, relevant decisions, scope, acceptance checks, branch, PR title and issue.
If you read sources for the design, name the parts that you used under "Read" in the spec. Use the format that the template gives: files with line ranges or grep patterns, fixture entry IDs, and a commit for a source outside this repository.

Before you rely on an external fact, use the researcher to verify it. The researcher reports evidence and proposed documentation wording. It does not edit files or write to external services.

Before you launch an implementer, make sure that the authorized workflow can commit, push and open a PR. If the project requires signed commits, make sure that the workflow can sign. If a necessary permission is missing, keep the concrete work reviewable. Report the permission that needs authorization. Do not start a second agent to get around a refusal.

## Review loop

1. Wait for the implementer to open or update its scoped PR and send its report.
2. Check CI in the main session.
3. For changes to code, scripts, CI or design documents, get an independent reviewer. Design documents are files that record project decisions, facts or planned work for agents to follow, such as decision records, facts files and briefs. A change to only other docs does not need review, unless the project requires it. A change to one configuration value is a trivial edit (see "When the workflow applies").
4. Give the reviewer the PR, the branch or head commit, and the spec. The reviewer uses a separate worktree, runs the required checks and reports verified findings.
5. If the reviewer reports that a permission refusal or a missing tool blocked a required check, follow the blocked-agent paragraph below. Do not launch another reviewer in the same environment. Verify the reviewer's Evidence field before you accept the review. The reviewed head SHA must equal the current PR head from the project PR tool. Each required check must have a command and an exit status. For a review with no findings, every required check must pass and agree with CI on that commit. For a review with findings, a failing check is valid when the findings report it or CI fails on that commit. If the Evidence field is missing, names a different head SHA, omits a required check or contradicts CI, the review is not done. Return the report to the reviewer or launch a new reviewer. Do not accept "Findings: none" without this evidence.
6. Send actionable findings back as a small fix-up spec for the same PR branch.
7. If a fix is a trivial edit (see "When the workflow applies"), do it yourself. Send each other fix to the implementer.
8. In the main session, choose the re-review for each fix-up round. Record the choice in the PR description under "Review rounds".
   - For a trivial fix or a fix that does not change logic, no re-review is needed unless the project requires it. This includes an exact trivial edit that the reviewer gave. Run the required checks, verify CI and record why you skipped re-review.
   - For a small, targeted fix-up that changes logic or behavior, get a new review. You can resume the previous reviewer if the earlier review was bounded, its worktree still exists and the round is quick enough for a warm prompt cache. Use native resume or `launch_role.py --resume`. With `launch_role.py --resume`, you can lower `--effort` for a narrow fix-up unless the owner chose the effort for this task. Changed effort on resume is verified on Claude Code. It is not yet verified on Codex or Antigravity (see [cross-host handoffs](references/cross-host.md)). Give the reviewer the new PR head and the fix-up diff. The reviewer must check out that head, run the required checks and report `Evidence`. If you are not sure, launch a new reviewer.
   - For a substantial logic rewrite, a large earlier review context or a long delay since the last review, launch a new reviewer at the full settings. Give it the earlier report and the diff since that report.
9. Give the PR to the owner. Include the validation, relevant findings and remaining owner-only actions.
10. Never merge without explicit authorization.

If publication is blocked, keep the required PR review pending. You can continue local inspection. Local inspection does not replace a review of the published PR head.

If an agent reports that it is blocked, inspect the exact refusal. Keep the worktree of the agent available. Do not try the blocked action again with a different tool or permission mode. Continue the work that the block does not affect. Send missing design decisions back to the owner. Routine implementation details stay with the implementer. For a role that the launcher started, resume it with the decision ([cross-host handoffs](references/cross-host.md)).

## Cost and scope

The main session waits by the "Waiting" section of [role-rules.md](references/role-rules.md) and its host file: [codex-role-rules.md](references/codex-role-rules.md), [claude-role-rules.md](references/claude-role-rules.md) or [antigravity-role-rules.md](references/antigravity-role-rules.md).

- Run independent work in parallel only after you assign files and worktrees that do not overlap.
- During planning or discussion, do not delegate, unless the user requests it. A design document that ends in a PR is not planning. It goes through the workflow (see "When the workflow applies").
- Keep handoffs, source reads and reports concise.
- Before you resume an agent, inspect its existing work. If only a trivial edit remains, do it yourself.
- Apply authorization and owner-only restrictions to every agent. Available tools and credentials do not authorize external messages, settings changes or deployments.
- If the project has a proposal tracker, put out-of-scope ideas there.
- Keep project-specific commands and policies in the project instructions. Do not put them in this shared plugin.

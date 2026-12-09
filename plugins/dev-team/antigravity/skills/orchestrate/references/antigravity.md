# Antigravity adapter

To start this workflow, use `/orchestrate`. The orchestrator reads the role
instructions from the installed plugin package. Antigravity reads `AGENTS.md`
natively, so a project does not need a separate instruction file for it.

Each Antigravity role prompt includes `role-rules.md` and
`antigravity-role-rules.md`. These files give the shared rules and the
Antigravity runtime rules. Use their "Waiting" sections for waits. Keep the
other runtime rules out of a spec.

## Plugin installation and validation

Install the Antigravity package with the `agy` CLI:

```sh
agy plugin install /path/to/plugins/dev-team/antigravity
```

Validate the generated package with:

```sh
agy plugin validate --strict /path/to/plugins/dev-team/antigravity
```

The package bundles the role files at `agents/implementer.md`,
`agents/researcher.md` and `agents/reviewer.md`, plus `plugin.json` and the
five shared skills under `skills/`.

## Native dispatch and model limits

Antigravity native `invoke_subagent` calls and agent frontmatter accept only
tier names: `inherit`, `flash_lite`, `flash` and `pro`. They do not accept
exact model IDs or effort levels. The bundled `agents/<role>.md` files leave
`model` unset so they do not override runtime selection.

When the resolved runtime specifies an exact model ID or effort level (such as
`gemini-4-neon` at `medium` or `gemini-4-carbon` at `high`), use a separate CLI
session through `scripts/launch_role.py --host antigravity`. Follow
[cross-host handoffs](cross-host.md). Keep the same role instructions and
handoff.

## Permissions and worktrees

For the implementer and the reviewer, do these steps:

1. Before you start the agents, create a different Git worktree for each agent.
2. Pass the absolute worktree path in each handoff.
3. Tell each agent to keep its commands and edits inside its assigned worktree.

A worktree separates files. A worktree is not a security boundary.

The bundled `agents/<role>.md` files do not create enforced read-only
sandboxes. Separate CLI sessions pass the project-authorized or default
Antigravity settings JSON file with `--settings`. Keep the no-write
instructions of the researcher in force. Also keep the actual session
permissions in force.

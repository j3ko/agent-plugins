# Agent Plugins

This repository contains reusable skills and development workflows for Claude Code, Codex and Antigravity.

## Installation

> [!WARNING]
> The marketplace was renamed from `j3ko-agents` to `j3ko-agent-plugins`.
> Update all references to the old name in settings and scripts, such as `dev-team@j3ko-agents`.
> If you installed the plugin before the rename, remove the `j3ko-agents` marketplace, then add the marketplace and install the plugin again.

### Claude Code

```sh
claude plugin marketplace add j3ko/agent-plugins
claude plugin install dev-team@j3ko-agent-plugins --scope project
```

To enable automatic updates, go to `/plugin` → Marketplaces → j3ko-agent-plugins → Enable auto-update.

### Codex CLI

```sh
codex plugin marketplace add j3ko/agent-plugins
codex plugin add dev-team@j3ko-agent-plugins
```

Codex checks for plugin updates when it starts. To refresh the marketplace on
demand, run `codex plugin marketplace upgrade j3ko-agent-plugins`.

`$orchestrate` reads the role prompts from its installed plugin package. It
requires Python 3.11 or later to read the bundled TOML files. No separate role
installation is needed. For direct use of named roles or a manual installation
of both skills and agents, follow the optional
[Codex role installation instructions](shared/dev-team/skills/orchestrate/references/codex.md#role-installation).

### Antigravity CLI

Install the generated Antigravity package from a local clone:

```sh
agy plugin install ./plugins/dev-team/antigravity
```

Validate the package with:

```sh
agy plugin validate --strict ./plugins/dev-team/antigravity
```

Antigravity reads `AGENTS.md` natively and loads the bundled skills and
`agents/*.md` role files from the installed plugin package. For native tier
limits and CLI dispatch details, see the
[Antigravity adapter reference](shared/dev-team/skills/orchestrate/references/antigravity.md).

## Project setup

Run `/dev-team:bootstrap` (`$bootstrap` in Codex, `/bootstrap` in Antigravity) in the project. The skill only reads
the project, then shows a plan. It changes files only after you approve the plan. You
can change the plan first. If you reject the plan, the run ends with no changes. To run
it again, use the same command. It replaces the earlier installation.

To install the lines yourself, add these two lines to the instructions that the agent
always loads: `AGENTS.md` for Codex and Antigravity, `CLAUDE.md` for Claude Code, or both through a link.

> In the main session, load `/dev-team:orchestrate` (`$orchestrate` in Codex,
> `/orchestrate` in Antigravity) before the first edit of each task that ends in a PR. A
> dev-team role follows its role prompt instead.

> Load `/dev-team:writing-for-agents` (`$writing-for-agents` in Codex,
> `/writing-for-agents` in Antigravity) before you write or edit technical prose:
> documentation, agent instructions, code comments, commit messages, PR descriptions and
> issues.

To enable the wait rule for long work, add this paragraph to each setup block in
`AGENTS.md`, `AGENTS.override.md` or `CLAUDE.md`. An import block keeps only
`@AGENTS.md`:

> While work runs, the wait costs no model turns, except when a tool time limit returns control. Start the work once. Then wait in one blocking call, or wait for a completion notification from the host. This rule applies to local commands, subagents and external jobs, such as jobs on another host, CI runs and remote queues. If the project has a blocking wait command for the job, use it. Otherwise, run one shell command that checks the job, sleeps a few minutes and repeats until the job ends. If a tool time limit returns control while the work still runs, continue the same wait. When the wait ends, collect the final output and exit status. Confirm that the tool call succeeded before you report a task, wait or notification. Codex: use a background session and `write_stdin` with empty input and `yield_time_ms` 300000 until it exits; use `timeout_ms` for a command whose known run time is shorter than the timeout; use `wait_agent` for a subagent (maximum 3600000 ms). If Codex sends a completion notification, wait for it before checking. Claude Code: in the main session, use Bash `run_in_background` and its exit notification; in a role, use foreground Bash waits with the longest permitted `timeout` (default ceiling 600000 ms, raised by `BASH_MAX_TIMEOUT_MS`), and continue the foreground wait on the same task at the limit; use a blocking Agent call or its completion notification for a native subagent. Antigravity: for `run_command`, set `WaitMsBeforeAsync` up to `10000` ms and wait for the completion notification instead of polling (set `NotificationTimeoutSeconds` for a still-running reminder); for `invoke_subagent`, wait for the completion message from the host; in headless `agy` runs, wait for long work in one blocking shell command before you return.

The orchestrate skill tells when the workflow applies. The writing-for-agents skill gives
the language rules. Put only the rules of the project in the project instructions, for
example its own review procedures or its exceptions.

## Skills

| Skill | Description | Claude Code | Codex | Antigravity |
|---|---|---|---|---|
| [bootstrap](shared/dev-team/skills/bootstrap/SKILL.md) | Install the project setup lines in the agent instruction files of a project, after you approve a plan. Only the user can start it. | `/dev-team:bootstrap` | `$bootstrap` | `/bootstrap` |
| [handoff](shared/dev-team/skills/handoff/SKILL.md) | Save task context in issues, documentation PRs or an OS temp file, then clean up session resources. | `/dev-team:handoff` | `$handoff` | `/handoff` |
| [orchestrate](shared/dev-team/skills/orchestrate/SKILL.md) | Coordinate implementation, research and independent PR review with dedicated agents. | `/dev-team:orchestrate` | `$orchestrate` | `/orchestrate` |
| [retro](shared/dev-team/skills/retro/SKILL.md) | Review a coding session and propose improvements to the environment of the agent. Only the user can start it. | `/dev-team:retro` | `$retro` | `/retro` |
| [writing-for-agents](shared/dev-team/skills/writing-for-agents/SKILL.md) | Style reference for skills, `AGENTS.md` and `CLAUDE.md`. The retro skill loads it. | `/dev-team:writing-for-agents` | `$writing-for-agents` | `/writing-for-agents` |

## Runtime agent choices

Tell the orchestrator which host, model and effort to use. For example:

> For this session, implement with Claude Sonnet at medium effort and review
> with Codex Sol at high effort.

Use this order of precedence for each field:

1. Task instructions.
2. Session preferences.
3. Project defaults.
4. Plugin defaults.

These choices apply to new agents. They do not change the installed configuration.

### Project defaults

Put `.dev-team.toml` at the root of the main checkout to set role defaults. Track the file
in Git to share the defaults, or make Git ignore it to keep them local. The orchestrator
reads the file in the main checkout, also when it works in a worktree:

```toml
[roles.implementer]
host = "claude"
model = "sonnet"
effort = "medium"

[roles.researcher]
host = "codex"
model = "luna"
effort = "high"

[roles.reviewer]
host = "codex"
model = "sol"
effort = "high"

[permissions]
codex = "/etc/codex/config.toml"
antigravity = "/etc/antigravity/settings.json"

[setup]
worktree = "none"
```

The optional `[permissions]` table names the permission file that you authorize for each
destination host. The orchestrator passes it to launched roles, so that you do not
have to give it for each task. In the example, `/etc/codex/config.toml` is the Codex
policy of a dev container, and `/etc/antigravity/settings.json` is its Antigravity
settings JSON file. A `claude` entry names a Claude Code settings JSON file.

The optional `[setup]` table states the worktree setup once. Set `worktree` to a
shell command or exactly `none` if the project needs no setup. The owner writes
the table or approves it in a bootstrap plan. The orchestrator copies the value
into each handoff. Without the table, roles find setup in the project instructions.

The orchestrator resolves shorthand such as `sol` using the selected host's available models.
Before it launches an agent, it states the exact model and effort.
If a selection is ambiguous or unavailable, it asks you to choose an alternative.

Use an exact model ID to keep the model selection fixed.
Set reasoning effort with the separate `effort` field.
For omitted roles and fields, the orchestrator uses the next source in the precedence order.
For validation and model selection details, see the
[project defaults reference](shared/dev-team/skills/orchestrate/references/project-defaults.md).

### Cross-host handoffs

For work on a different host, the orchestrator uses the destination CLI with an
assigned worktree and explicit launch arguments. Both CLIs must be already
installed and signed in. The launcher `scripts/launch_role.py` of the orchestrate
skill builds the handoff, starts the destination CLI and collects the report.
For role transfer, project permission settings and
validation limits, refer to the
[cross-host handoff reference](shared/dev-team/skills/orchestrate/references/cross-host.md).

## Validation

To run the same checks as CI, use Python 3.11 or later. You do not need other dependencies.

```sh
python3 scripts/build.py --check
python3 scripts/check_skill_metadata.py
python3 -m unittest discover -s tests -v
```

The metadata check covers existing `shared/dev-team/skills/*/agents/openai.yaml`
files. It supports only a subset of YAML with these fields:

- `interface.display_name`: Required.
- `interface.short_description`: Required. Use 25–64 characters.
- `policy.allow_implicit_invocation`: Optional. Use `true` or `false`.

The two interface fields must use JSON double-quoted strings. Blank lines and
whole-line comments are permitted. The checker is not a general YAML parser.
Before you add other metadata fields or YAML syntax, extend the checker.

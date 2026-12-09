# Rules for each project state

Read this file in the Plan phase, after Inspect. Each section names one state.
Apply the section that matches each target file. Each relative path in this file
starts at the directory of this skill (`skills/bootstrap/`).

## Choose the target files

Treat `.claude/CLAUDE.md` as `CLAUDE.md`. If both exist, Claude Code loads
both. Put the block in one of them only (prefer the root `CLAUDE.md`). Report
the setup lines in the other file as redundant. Use the real file at the end of
each symlink or `@` import chain as the target. Edit a real file once, even if
two names lead to it.

| State | Plan |
|---|---|
| No agent files | Create `AGENTS.md` with the block. Create `CLAUDE.md` as a relative symlink to `AGENTS.md`. |
| No agent files, and symlinks do not work | Create `AGENTS.md` with the block. Create `CLAUDE.md` that holds a block whose only content is the line `@AGENTS.md`. State this fallback in the plan. |
| `CLAUDE.md` links or imports `AGENTS.md`, or the reverse | Edit the real file once. |
| `AGENTS.md` only | Put the block in it. Offer a `CLAUDE.md` symlink, because Claude Code does not read `AGENTS.md`. |
| `CLAUDE.md` only | Put the block in it. If Codex or Antigravity is installed, offer two options: create `AGENTS.md` with its own block, or move the content to `AGENTS.md` and link `CLAUDE.md` to it. Recommend the option with the fewest changes. |
| Two separate files | Put a block in each. If the plan includes the wait rule, put it in each block. |

Symlinks do not work if `git config core.symlinks` is `false`, or if the
system is Windows without the right to create symlinks.

## Place the block

If the file has unmarked setup lines, replace them in place with the block.
Keep each project-specific sentence that extends those lines outside the block,
directly after it. Otherwise, append the block at the end of the file, after
one blank line.

Do not restructure files without approval. Put each restructuring option in the
plan as a numbered question.

## Files that the skill only reads

- `CLAUDE.local.md` and the user-global files: read them for conflicts. Never
  edit them. Report each conflict for the user to fix.
- `AGENTS.override.md`: read it for conflicts. Edit it only if the user asks.
  Codex loads at most one file in each directory, and checks `AGENTS.override.md`
  before `AGENTS.md`. If a non-empty `AGENTS.override.md` exists in the project
  root, state in the plan that Codex
  does not load `AGENTS.md` there. Ask which file gets the Codex block. The same
  rule applies to the Codex home: a global `AGENTS.md` is ignored when a
  non-empty global `AGENTS.override.md` exists. Read the global override for
  conflicts.
- Nested `AGENTS.md`, `AGENTS.override.md` and `CLAUDE.md`: install only at the
  repository root. Read the nested files for conflicts, and report each
  conflict.

## Codex and Antigravity detection

Antigravity reads `AGENTS.md` natively, the same file as Codex.

Codex is installed if at least one of these is true:

- `command -v codex` finds it.
- `$CODEX_HOME` is set and names a directory that exists, or `~/.codex` is a
  directory.
- The project has a `.codex/` directory.

Antigravity is installed if at least one of these is true:

- `command -v agy` finds it.
- `~/.gemini/antigravity-cli` is a directory.

If Codex or Antigravity is installed, put the wait rule in the plan. If neither
is installed, ask the user whether to include the wait rule. If the plan includes
the wait rule, put it in each installed block for every host. An import block
keeps only `@AGENTS.md`.

## Project defaults

### Inspect

Find `.dev-team.toml` in the main checkout. For Git projects, run
`git rev-parse --path-format=absolute --git-common-dir`: if the final path component
is `.git`, use its parent as the main checkout; otherwise, tell the owner and use
the root that the project instructions identify. For other projects, use the root
that the project instructions identify.

Read only the file in that directory, even when the current directory is a linked
worktree. If the file is absent there but exists in the current worktree, report
the difference. Record whether the main checkout's file exists and has `[setup]`.
Record the project's worktree setup and its evidence. Cite `file:line` in the
project instructions, a setup script, the devcontainer or the README.
Record the file state as for other target files, including whether Git ignores it.

### Plan

If `.dev-team.toml` exists and has no `[setup]` table, propose an item that appends
`[setup]` with `worktree = "<command>"` or `worktree = "none"`. Include the evidence
and the exact text. The value must be a nonempty string. Use exactly `none` when
the project needs no setup. If the evidence is unclear, put a question for the
user in the plan. Do not guess the value.

If the file has `[setup]`, plan no change to it. Report a difference between the
setting and the evidence as a conflict. If the file does not exist, plan no action
for it. Do not create the file.

If Git ignores the file, state in the plan that Git cannot undo the change.
Apply the "Other states" rules to this file, except for the separator newline
required below. A setup action needs the same plan approval as the other file actions.

### Apply

Append the approved table to the end of the existing file. Keep all other text
unchanged, including comments, order and formatting. If the existing file has no
trailing newline, add a separator newline before the new table. Write only to
the file in the main checkout that the plan identified.

### Verify

Make sure that the file parses as TOML and that `setup.worktree` equals the
approved value.

## Earlier installation

If no file needs a change, report "no changes", write nothing and stop. Before
you stop, report each conflict that you found in a file that the skill only
reads (see "Files that the skill only reads"). This is the only place that
states this rule.

Find each start and end line before you plan an edit.

| State of the file | Plan |
|---|---|
| One well-formed block, text equal to the current text | No change for this file. |
| Marked import block (only the line `@AGENTS.md`) | A bootstrap installation. No change. |
| Unmarked file that holds only `@AGENTS.md` | A best-effort match. Propose to wrap the line in markers. |
| Symlink to the file that has the setup block | No change. It cannot hold a marker. Recognize it by its target. |
| One well-formed block, text equal to a known version | Replace the contents with the current text. If the old block has the wait rule, keep the wait rule in the new block. |
| One well-formed block, text equal to no known version | The user edited it. Show the difference and ask. |
| More than one block | Propose to merge them into one block. |
| Malformed markers: a start with no end, nested markers or reversed order | Stop the plan for this file. Report it and ask. |

## Other states

- Generated file (a header such as "generated", or a build script that writes
  it): propose to edit its source. Ask before you edit.
- File that the user cannot write: report it. Plan no edit for it.
- Dangling symlink, or symlink that points outside the repository: report it
  and ask. Never follow it to write outside the repository.
- Uncommitted changes in a target file: state them in the plan.
- Edited files keep their encoding, line endings and trailing newline. If the
  file has no trailing newline, keep it that way.
- Directory that is not a Git repository: the current directory is the project
  root, and "outside the repository" means outside that directory. Warn that Git
  cannot undo the change.
- Linked worktree, not the main checkout: warn that the files belong to this
  worktree branch.

## Conflicts and redundancies

Read every loaded instruction. Quote each finding with `file:line`. Find:

1. Setup lines outside a marker block. This includes older versions and
   paraphrases.
2. Rules that the orchestrate or writing-for-agents skill already gives
   (redundant). Read the `SKILL.md` of both skills first. Their paths are
   `../orchestrate/SKILL.md` and `../writing-for-agents/SKILL.md`, relative to
   the directory of this skill.
3. Rules that contradict those skills, for example "never use subagents", "push
   directly to main" or "no review needed".
4. An older wait rule, or a reference to the removed Codex wait-rule hook or
   role-sync hook.

For each finding, propose remove, replace or keep, with a reason. Keep the
rules that belong only to the project. The user approves each removal.

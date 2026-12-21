#!/usr/bin/env python3
"""Launch one dev-team role in a separate Codex, Claude Code or Antigravity CLI session.

The launcher builds the handoff from the packaged role instructions and a spec
file, starts the destination CLI in the assigned worktree and collects the
report. It reads permission settings only from the file that --permissions
names, or else from the file that the [permissions] table of the
--project-defaults file names for the destination host. Without either, the
configured policy of the destination stays in effect. The launcher does not install software and does not change
persistent configuration.

A report whose first nonempty line gives Result: blocked has status blocked.
Failure reasons take priority. Codex, Claude Code and Antigravity sessions can resume from an earlier dispatch.

Exit status: 0 = the report is collected or blocked, 1 = the dispatch failed,
2 = the arguments are not valid.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
import tomllib

PACKAGE = Path(__file__).resolve().parents[3]
ROLES = ("implementer", "researcher", "reviewer")
HOSTS = ("claude", "codex", "antigravity")
DISPATCH_FIELDS = ("role", "host", "model", "effort", "worktree")
RESUME_PATH_ERROR = ("--resume must be the absolute path of the --output-dir directory of an earlier dispatch, "
                     "not a thread ID, session ID or conversation ID")
CODEX_PERMISSION_KEYS = ("sandbox_mode", "approval_policy")
RESEARCHER_DISALLOWED_TOOLS = ("Edit", "Write", "NotebookEdit")


class UsageError(Exception):
    """The arguments or the input files are not valid."""


def role_body(role: str, host: str) -> str:
    """Return the role instructions from the package that contains this script."""
    claude = PACKAGE / "agents" / f"{role}.md"
    codex_candidates = (
        PACKAGE / "agents" / f"dev-team-{role}.toml",
        # Layout of scripts/install_codex.py: <project>/.agents/skills and <project>/.codex/agents.
        PACKAGE.parent / ".codex" / "agents" / f"dev-team-{role}.toml",
    )
    if claude.is_file():
        text = claude.read_text()
        end = text.find("\n---\n", 4) if text.startswith("---\n") else -1
        if end < 0:
            raise UsageError(f"{claude}: YAML frontmatter not found")
        body = text[end + 5:].lstrip("\n")
    else:
        for path in codex_candidates:
            if path.is_file():
                body = tomllib.loads(path.read_text()).get("developer_instructions")
                if not isinstance(body, str):
                    raise UsageError(f"{path}: developer_instructions must be a string")
                break
        else:
            raise UsageError(f"Role instructions for {role} not found near {PACKAGE}")
    if not body.strip():
        raise UsageError(f"Role instructions for {role} are empty")
    references = Path(__file__).resolve().parents[1] / "references"
    rule_files = json.loads((references / "role-rules.json").read_text())

    def read_rules(filename: str) -> str:
        path = references / filename
        text = path.read_text().strip()
        if "## Waiting" not in text.splitlines():
            raise UsageError(f"{path}: missing Waiting section")
        return text

    common = read_rules("role-rules.md")
    for filename in sorted(set(rule_files.values())):
        rules = read_rules(filename)
        suffix = "\n\n" + common + "\n\n" + rules
        if body.rstrip().endswith(suffix):
            body = body.rstrip()[:-len(suffix)]
    rules = read_rules(rule_files[host])
    body = body.rstrip() + "\n\n" + common + "\n\n" + rules + "\n"
    return body


def absolute(value: str, name: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        raise UsageError(f"--{name} must be an absolute path: {value}")
    return path.resolve()


def runtime_value(value: str, name: str) -> str:
    if not value or value.startswith("-") or not value.isprintable() or any(c.isspace() for c in value):
        raise UsageError(f"--{name} is not a valid value: {value!r}")
    return value


def project_permissions(host: str, defaults: Path) -> Path | None:
    """Return the permission file that the [permissions] table of .dev-team.toml names for the host."""
    if not defaults.is_file():
        raise UsageError(f"--project-defaults is not a file: {defaults}")
    try:
        table = tomllib.loads(defaults.read_text()).get("permissions", {})
    except tomllib.TOMLDecodeError as error:
        raise UsageError(f"{defaults}: not valid TOML: {error}") from error
    if not isinstance(table, dict) or set(table) - {"codex", "claude", "antigravity"}:
        raise UsageError(
            f"{defaults}: [permissions] must be a table with only the keys codex, claude and antigravity"
        )
    value = table.get(host)
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise UsageError(f"{defaults}: permissions.{host} must be a nonempty string")
    return absolute(value, f"project-defaults permissions.{host}")


def permission_arguments(host: str, path: Path | None) -> tuple[list[str], dict[str, object]]:
    """Return the CLI arguments and a description of the permission settings."""
    if path is None:
        return [], {"source": None, "note": "the configured policy of the destination stays in effect"}
    if not path.is_file():
        raise UsageError(f"--permissions is not a file: {path}")
    if host in ("claude", "antigravity"):
        try:
            settings = json.loads(path.read_text())
        except json.JSONDecodeError as error:
            raise UsageError(f"{path}: not valid JSON: {error}") from error
        if not isinstance(settings, dict):
            label = "Claude" if host == "claude" else "Antigravity"
            raise UsageError(f"{path}: {label} settings must be a JSON object")
        return ["--settings", str(path)], {"source": str(path), "settings": settings}
    try:
        settings = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as error:
        raise UsageError(f"{path}: not valid TOML: {error}") from error
    arguments: list[str] = []
    applied: dict[str, str] = {}
    for key in CODEX_PERMISSION_KEYS:
        if key in settings:
            if not isinstance(settings[key], str):
                raise UsageError(f"{path}: {key} must be a string")
            arguments += ["-c", f"{key}={json.dumps(settings[key])}"]
            applied[key] = settings[key]
    ignored = sorted(set(settings) - set(CODEX_PERMISSION_KEYS))
    return arguments, {"source": str(path), "settings": applied, "ignored_keys": ignored}


def run(command: list[str], cwd: Path, stdin: Path, stdout: Path, stderr: Path) -> tuple[int | None, str | None]:
    """Run the destination CLI. Send a termination signal on to it."""
    with open(stdin) as source, open(stdout, "w") as output, open(stderr, "w") as errors:
        try:
            process = subprocess.Popen(command, cwd=cwd, stdin=source, stdout=output, stderr=errors)
        except OSError as error:
            return None, f"cannot start {command[0]}: {error}"

        def forward(number: int, _frame: object) -> None:
            process.send_signal(number)

        previous = {number: signal.signal(number, forward) for number in (signal.SIGTERM, signal.SIGINT)}
        try:
            return process.wait(), None
        finally:
            for number, handler in previous.items():
                signal.signal(number, handler)


def collect_codex_failure(events: Path) -> dict[str, object]:
    """Return the cause and message from the last Codex failure event."""
    failed = None
    fallback = None
    try:
        with events.open(errors="replace") as source:
            for line in source:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(event, dict):
                    continue
                if event.get("type") == "turn.failed":
                    failed = event
                elif event.get("type") == "error":
                    fallback = event
    except OSError:
        return {}
    event = failed if failed is not None else fallback
    if event is None:
        return {}
    error = event.get("error") if failed is not None else event
    message = error.get("message") if isinstance(error, dict) else None
    if not isinstance(message, str):
        return {}
    now = datetime.now()
    lowered = message.lower()
    cause = ("usage_limit" if "usage limit" in lowered else
             "max_output_tokens" if "max_output_tokens" in lowered else "other")
    result: dict[str, object] = {"cause": cause, "error": message}
    if cause == "usage_limit":
        result["retry_at"] = None
        match = re.search(r"try again at (.+?)(?:\.\s*)?$", message, re.IGNORECASE)
        if match:
            reset = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r"\1", match[1], flags=re.IGNORECASE)
            try:
                if "," in reset:
                    retry = datetime.strptime(reset, "%b %d, %Y %I:%M %p")
                else:
                    clock = datetime.strptime(reset, "%I:%M %p")
                    retry = now.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
                    if retry <= now:
                        retry += timedelta(days=1)
                result["retry_at"] = retry.astimezone(timezone.utc).isoformat()
            except (ValueError, OverflowError):
                pass
    return result


def collect_claude(events: Path, report: Path) -> tuple[list[str], list[str]]:
    """Write the Claude result to the report. Return failure reasons and reported models."""
    try:
        data = json.loads(events.read_text())
    except (OSError, json.JSONDecodeError) as error:
        return [f"Claude output is missing or malformed: {error}"], []
    if isinstance(data, list):
        results = [item for item in data if isinstance(item, dict) and item.get("type") == "result"]
        data = results[-1] if results else None
    if not isinstance(data, dict):
        return ["Claude output has no result object"], []
    reasons = []
    if data.get("type") != "result" or data.get("subtype") != "success" or data.get("is_error") is not False:
        reasons.append(
            f"Claude result is not a success: type={data.get('type')!r} "
            f"subtype={data.get('subtype')!r} is_error={data.get('is_error')!r}"
        )
    denials = data.get("permission_denials") or []
    if denials:
        reasons.append(f"Claude reports {len(denials)} permission denial(s); see {events}")
    if isinstance(data.get("result"), str):
        report.write_text(data["result"])
    else:
        reasons.append("Claude result has no string value")
    usage = data.get("modelUsage")
    return reasons, sorted(usage) if isinstance(usage, dict) else []


def collect_antigravity(events: Path, report: Path) -> tuple[list[str], list[str]]:
    """Write the Antigravity result to the report. Return failure reasons and reported models."""
    models: set[str] = set()
    denials = 0
    agent_responses: dict[int | str, list[str]] = {}
    last_result: dict[str, object] | None = None
    try:
        with events.open(errors="replace") as source:
            for line in source:
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(event, dict):
                    continue
                kind = event.get("event")
                if kind == "init":
                    init_data = event.get("init")
                    if isinstance(init_data, dict):
                        model = init_data.get("model")
                        if isinstance(model, str) and model.strip():
                            models.add(model)
                elif kind == "step_update":
                    step = event.get("step_update")
                    if isinstance(step, dict):
                        if step.get("step_type") == "agent_response":
                            step_index = step.get("step_index")
                            text_delta = step.get("text_delta")
                            if (isinstance(step_index, (int, str)) and not isinstance(step_index, bool)
                                    and isinstance(text_delta, str)):
                                agent_responses.setdefault(step_index, []).append(text_delta)
                        if step.get("state") == "ERROR":
                            tool_info = step.get("tool_info")
                            error = tool_info.get("error") if isinstance(tool_info, dict) else None
                            message = error.get("message") if isinstance(error, dict) else None
                            if isinstance(message, str):
                                lowered = message.lower()
                                if "permission check failed" in lowered or "permission denied" in lowered:
                                    denials += 1
                elif kind == "result" and isinstance(event.get("result"), dict):
                    last_result = event["result"]
                elif "status" in event and "response" in event:
                    last_result = event
    except OSError as error:
        return [f"Antigravity output is missing or unreadable: {error}"], []
    reasons: list[str] = []
    if denials:
        reasons.append(f"Antigravity reports {denials} permission denial(s); see {events}")
    if last_result is None:
        reasons.append("Antigravity output has no result object")
        return reasons, sorted(models)
    status = last_result.get("status")
    if status != "SUCCESS":
        reasons.append(
            f"Antigravity result is not a success: status={status!r} error={last_result.get('error')!r}"
        )
    response = last_result.get("response")
    if isinstance(response, str):
        final_response = next(
            (text for parts in reversed(agent_responses.values()) if (text := "".join(parts)).strip()),
            None,
        )
        report.write_text(final_response if final_response is not None else response)
    else:
        reasons.append("Antigravity result has no string response")
    return reasons, sorted(models)


def resume_dispatch(directory: Path, output: Path, given: dict[str, str | None]) -> dict[str, str]:
    """Read the earlier dispatch and return the role, host, model, effort and worktree for the resume.

    An omitted value comes from dispatch.json. A given role, host, model or worktree must
    agree with dispatch.json. A given effort replaces the effort in dispatch.json.
    """
    if directory == output:
        raise UsageError("--resume and --output-dir must differ")
    if not directory.is_dir():
        raise UsageError(f"{RESUME_PATH_ERROR}: {directory}")
    try:
        dispatch = json.loads((directory / "dispatch.json").read_text())
    except json.JSONDecodeError as error:
        raise UsageError(f"{directory}/dispatch.json is not valid JSON: {error}") from error
    if not isinstance(dispatch, dict):
        raise UsageError(f"{directory}/dispatch.json must be a JSON object")
    resolved: dict[str, str] = {}
    for field, value in given.items():
        recorded = dispatch.get(field)
        if value is None:
            try:
                if not isinstance(recorded, str):
                    raise UsageError(field)
                if field == "role" and recorded not in ROLES or field == "host" and recorded not in HOSTS:
                    raise UsageError(field)
                value = str(absolute(recorded, field)) if field == "worktree" else runtime_value(recorded, field)
            except UsageError:
                hint = ". Give --effort" if field == "effort" else ""
                raise UsageError(f"{directory}/dispatch.json has no valid {field}: {recorded!r}{hint}") from None
        elif field != "effort" and recorded != value:
            raise UsageError(f"--{field} differs from {field} in {directory}/dispatch.json: {recorded!r}")
        resolved[field] = value
    return resolved


def resume_thread(directory: Path, host: str) -> str:
    """Return the thread ID, session ID or conversation ID of the earlier dispatch."""
    if host == "claude":
        try:
            data = json.loads((directory / "events.json").read_text())
        except json.JSONDecodeError as error:
            raise UsageError(f"{directory}/events.json is not valid JSON: {error}") from error
        if isinstance(data, list):
            results = [item for item in data if isinstance(item, dict) and item.get("type") == "result"]
            data = results[-1] if results else None
        if (not isinstance(data, dict) or data.get("type") != "result"
                or not isinstance(data.get("session_id"), str) or not data["session_id"].strip()):
            raise UsageError(f"{directory}/events.json must contain a result object with a nonempty session_id")
        return data["session_id"]
    try:
        with (directory / "events.jsonl").open() as source:
            event = json.loads(source.readline())
    except json.JSONDecodeError as error:
        raise UsageError(f"{directory}/events.jsonl has no valid first event") from error
    if host == "codex":
        if (not isinstance(event, dict) or event.get("type") != "thread.started"
                or not isinstance(event.get("thread_id"), str) or not event["thread_id"].strip()):
            raise UsageError(f"{directory}/events.jsonl must start with thread.started and a nonempty thread_id")
        return event["thread_id"]
    if (not isinstance(event, dict) or event.get("event") != "init"
            or not isinstance(event.get("conversation_id"), str) or not event["conversation_id"].strip()):
        raise UsageError(f"{directory}/events.jsonl must start with init and a nonempty conversation_id")
    return event["conversation_id"]


def report_blocked(report: Path) -> bool:
    """Check the Result field on the first nonempty report line."""
    line = next((line for line in report.read_text().splitlines() if line.strip()), "")
    line = line.lstrip(" \t-*#").replace("*", "").replace("_", "").strip()
    return re.match(r"result:\s*blocked\b", line, re.IGNORECASE) is not None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # With --resume, an omitted value comes from the dispatch.json of the earlier dispatch.
    parser.add_argument("--role", choices=ROLES, help="Role to launch. Required without --resume")
    parser.add_argument("--host", choices=HOSTS, help="Destination host. Required without --resume")
    parser.add_argument("--model", help="Resolved model ID or alias of the destination host. Required without --resume")
    parser.add_argument("--effort", help="Resolved effort level of the destination host. Required without --resume. "
                        "With --resume, it can differ from the earlier dispatch")
    parser.add_argument("--worktree", help="Absolute path of the assigned worktree. Required without --resume")
    parser.add_argument("--spec", required=True, help="Absolute path of the handoff spec file")
    parser.add_argument("--output-dir", required=True, help="Absolute dispatch directory outside the worktree")
    parser.add_argument("--permissions", help="Absolute path of the permission file that the project authorizes "
                        "(Codex: TOML with sandbox_mode and approval_policy; Claude or Antigravity: settings JSON)")
    parser.add_argument("--project-defaults", help="Absolute path of the project's .dev-team.toml. Its [permissions] "
                        "table names the permission file of each host. --permissions has priority")
    parser.add_argument("--resume", metavar="PREVIOUS_OUTPUT_DIR",
                        help="Absolute path of the --output-dir directory of an earlier "
                        "dispatch to resume. Do not give a thread ID, session ID or conversation ID. An omitted --role, "
                        "--host, --model, --effort or --worktree comes from its dispatch.json")
    parser.add_argument("--dry-run", action="store_true", help="Print the settings and the command; write no files and do not launch")
    args = parser.parse_args()

    try:
        given: dict[str, str | None] = {
            "role": args.role, "host": args.host,
            "model": runtime_value(args.model, "model") if args.model is not None else None,
            "effort": runtime_value(args.effort, "effort") if args.effort is not None else None,
            "worktree": str(absolute(args.worktree, "worktree")) if args.worktree is not None else None,
        }
        output = absolute(args.output_dir, "output-dir")
        if args.resume is not None and not Path(args.resume).is_absolute():
            raise UsageError(f"{RESUME_PATH_ERROR}: {args.resume!r}")
        resumed_from = Path(args.resume).resolve() if args.resume is not None else None
        if resumed_from is None:
            missing = [f"--{field}" for field in DISPATCH_FIELDS if given[field] is None]
            if missing:
                raise UsageError("these arguments are required without --resume: " + ", ".join(missing))
            values = {field: str(value) for field, value in given.items()}
        else:
            values = resume_dispatch(resumed_from, output, given)
        # The code below reads the resolved values from args.
        args.role, args.host = values["role"], values["host"]
        model, effort, worktree = values["model"], values["effort"], Path(values["worktree"])
        spec = absolute(args.spec, "spec")
        permissions = absolute(args.permissions, "permissions") if args.permissions else None
        if permissions is None and args.project_defaults is not None:
            permissions = project_permissions(args.host, absolute(args.project_defaults, "project-defaults"))
        if not worktree.is_dir():
            raise UsageError(f"--worktree is not a directory: {worktree}")
        if not spec.is_file():
            raise UsageError(f"--spec is not a file: {spec}")
        if output == worktree or worktree in output.parents:
            raise UsageError(f"--output-dir must be outside the worktree: {output}")
        files = {
            "role_prompt": output / "role_prompt.md",
            "handoff": output / "handoff.md",
            "events": output / ("events.json" if args.host == "claude" else "events.jsonl"),
            "errors": output / "errors.log",
            "report": output / "report.md",
            "dispatch": output / "dispatch.json",
        }
        if args.host == "antigravity":
            files["input"] = output / "input.jsonl"
        existing = [str(path) for path in files.values() if path.exists() or path.is_symlink()]
        if existing:
            raise UsageError("--output-dir has files of an earlier dispatch: " + ", ".join(existing))
        resume_id = resume_thread(resumed_from, args.host) if resumed_from else None
        role = role_body(args.role, args.host) if resumed_from is None else ""
        spec_text = spec.read_text()
        if not spec_text.strip():
            raise UsageError(f"--spec is empty: {spec}")
        # The launcher owns the report file. A role that writes it makes Codex fail or Claude lose the report.
        report_names = {str(files["report"]), str(Path(args.output_dir) / "report.md")}
        if any(name in spec_text for name in report_names):
            raise UsageError(f"--spec names the report file of the launcher: {files['report']}. "
                             "Set 'Report destination' to 'final message'")
        permission_args, permission_summary = permission_arguments(args.host, permissions)
        # codex exec and agy stream-json cannot select a custom role by name, so their handoff holds the role body.
        handoff = (f"# Role instructions\n\n{role.rstrip()}\n\n# Handoff\n\n{spec_text}"
                   if args.host in ("codex", "antigravity") and resumed_from is None else spec_text)
        if not args.dry_run:
            output.mkdir(parents=True, exist_ok=True)
            if resumed_from is None:
                files["role_prompt"].write_text(role)
            files["handoff"].write_text(handoff)
            if args.host == "antigravity":
                files["input"].write_text(
                    json.dumps({"event": "user", "message": {"content": handoff}}, ensure_ascii=False) + "\n"
                )
    except (UsageError, OSError, UnicodeDecodeError) as error:
        # No launch occurred. An unreadable input file or output directory is a usage error too.
        print(f"launch_role: {error}", file=sys.stderr)
        return 2

    if args.host == "codex":
        command = ["codex", *permission_args, "exec",
                   *(["resume"] if resumed_from else ["-C", str(worktree)]), "--model", model,
                   "-c", f"model_reasoning_effort={json.dumps(effort)}",
                   "--json", "-o", str(files["report"]), *([resume_id] if resumed_from else []), "-"]
    elif args.host == "antigravity":
        command = ["agy", *permission_args, "--model", model, "--effort", effort,
                   *(["--resume", resume_id] if resumed_from else []),
                   "--input-format", "stream-json", "--output-format", "stream-json"]
    else:
        command = ["claude", "-p",
                   *(["--resume", resume_id] if resumed_from else
                     ["--append-system-prompt-file", str(files["role_prompt"])]),
                   "--model", model, "--effort", effort, *permission_args]
        if args.role == "researcher":
            command += ["--disallowedTools", *RESEARCHER_DISALLOWED_TOOLS]
        command += ["--output-format", "json"]

    summary: dict[str, object] = {
        "status": "dry-run" if args.dry_run else "launched",
        "role": args.role, "host": args.host, "model": model, "effort": effort,
        "worktree": str(worktree), "permissions": permission_summary, "command": command,
        "files": {name: str(path) for name, path in files.items()},
    }
    if resumed_from:
        id_key = {"codex": "thread_id", "antigravity": "conversation_id", "claude": "session_id"}[args.host]
        summary.update({"resumed_from": str(resumed_from), id_key: resume_id})
    # Show the resolved settings before the launch, so that the caller can inspect them.
    print(json.dumps(summary, indent=2), file=sys.stderr, flush=True)
    if args.dry_run:
        print(json.dumps(summary, indent=2))
        return 0

    stdin_file = files["input"] if args.host == "antigravity" else files["handoff"]
    exit_status, start_error = run(command, worktree, stdin_file, files["events"], files["errors"])
    reasons = [start_error] if start_error else []
    models: list[str] = []
    if start_error is None:
        if exit_status != 0:
            reasons.append(f"{args.host} exit status is {exit_status}; see {files['errors']}")
        if args.host == "codex" and exit_status != 0:
            failure = collect_codex_failure(files["events"])
            if failure:
                summary.update(failure)
                reasons.append(f"codex failure cause is {failure['cause']}")
        if args.host == "claude":
            claude_reasons, models = collect_claude(files["events"], files["report"])
            reasons += claude_reasons
        elif args.host == "antigravity":
            antigravity_reasons, models = collect_antigravity(files["events"], files["report"])
            reasons += antigravity_reasons
        if not files["report"].is_file() or not files["report"].read_text().strip():
            reasons.append("the report is missing or empty")
    summary.update({
        "status": "failed" if reasons else "blocked" if report_blocked(files["report"]) else "collected",
        "exit_status": exit_status, "reasons": reasons, "reported_models": models,
    })
    text = json.dumps(summary, indent=2)
    files["dispatch"].write_text(text + "\n")
    print(text)
    return 1 if reasons else 0


if __name__ == "__main__":
    raise SystemExit(main())

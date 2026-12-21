from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]

# A stand-in for both destination CLIs. It records its invocation and then
# writes the output that FAKE_MODE selects.
FAKE_CLI = '''#!{python}
import json, os, sys
from pathlib import Path
name = Path(sys.argv[0]).name
args = sys.argv[1:]
handoff = sys.stdin.read()
Path(os.environ["FAKE_RECORD"]).write_text(json.dumps(
    {{"name": name, "args": args, "cwd": os.getcwd(), "stdin": handoff}}))
mode = os.environ.get("FAKE_MODE", "ok")
if mode == "sleep":
    import time
    time.sleep(60)
if mode == "exit3":
    print("boom", file=sys.stderr)
    raise SystemExit(3)
if name == "codex" and mode == "invalid-utf8":
    sys.stdout.buffer.write(b"\\xff\\n")
    sys.stdout.buffer.write((json.dumps(
        {{"type": "turn.failed", "error": {{"message": "Connection failed"}}}}
    ) + "\\n").encode())
    raise SystemExit(1)
if name == "codex" and mode.startswith("failure-"):
    endings = {{
        "failure-date": [
            {{"type":"error","message":"You’ve hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at Dec 1st, 2026 12:50 AM."}},
            {{"type":"turn.failed","error":{{"message":"You’ve hit your usage limit. ... try again at Dec 1st, 2026 12:50 AM."}}}},
        ],
        "failure-time": [
            {{"type":"error","message":"You’ve hit your usage limit. ... try again at 7:48 PM."}},
            {{"type":"turn.failed","error":{{"message":"You’ve hit your usage limit. ... try again at 7:48 PM."}}}},
        ],
        "failure-tokens": [
            {{"type":"error","message":"Incomplete response returned, reason: max_output_tokens"}},
            {{"type":"turn.failed","error":{{"message":"Incomplete response returned, reason: max_output_tokens"}}}},
        ],
        "failure-unparseable": [
            {{"type":"turn.failed","error":{{"message":"You’ve hit your usage limit. ... try again at unknown."}}}},
        ],
        "failure-other": [
            {{"type":"error","message":"earlier error"}},
            {{"type":"error","message":"Connection failed"}},
        ],
    }}
    print(json.dumps({{"type":"turn.failed","error":{{"message":"earlier failure"}}}})
          if mode != "failure-other" else "null")
    for event in endings[mode]:
        print(json.dumps(event, ensure_ascii=False, separators=(",", ":")))
    if mode == "failure-date":
        print("not JSON")
        print("[]")
        print(json.dumps({{"type":"error","message":"later error"}}))
    raise SystemExit(1)
report = (
    "codex final report\\n" if name == "codex"
    else "antigravity final report" if name == "agy"
    else "claude final report"
)
if mode.startswith("blocked"):
    report = "\\nResult: blocked: decision needed\\n"
if mode == "blocked-markup":
    report = "\\n- **Result:** Blocked: decision needed\\n"
if mode == "later-blocked":
    report = "Result: complete\\nResult: blocked: later line\\n"
if name == "codex":
    print(json.dumps({{"type": "thread.started", "thread_id": "test-thread"}}))
    print(json.dumps({{"type": "event", "text": handoff}}))
    if mode != "empty":
        Path(args[args.index("-o") + 1]).write_text(report)
    if mode == "blocked-failed":
        raise SystemExit(1)
elif name == "agy":
    if mode == "malformed":
        print("not json")
    elif mode == "bare-error":
        print(json.dumps({{"status": "ERROR", "response": "", "error": "invalid model"}}))
        raise SystemExit(1)
    else:
        print(json.dumps({{"event": "init", "conversation_id": "test-conv", "init": {{"model": "agy-test-model"}}}}))
        if mode == "denied":
            print(json.dumps({{"event": "step_update", "step_update": {{
                "step_index": 3,
                "state": "ERROR",
                "step_type": "tool",
                "tool_name": "write_file",
                "tool_info": {{"error": {{"type": "TOOL_ERROR", "message": "permission check failed for write_file"}}}},
            }}}}))
        if mode == "narration-blocked":
            narration = "Checking the worktree first.\\n"
            blocked = "Result: blocked: need owner approval\\n"
            print(json.dumps({{"event": "step_update", "step_update": {{
                "step_index": 56, "step_type": "agent_response", "text_delta": narration,
            }}}}))
            print(json.dumps({{"event": "step_update", "step_update": {{
                "step_index": 69, "step_type": "agent_response", "text_delta": "Result: blocked: ",
            }}}}))
            print(json.dumps({{"event": "step_update", "step_update": {{
                "step_index": 69, "step_type": "agent_response", "text_delta": "need owner approval\\n",
            }}}}))
            print(json.dumps({{"event": "result", "result": {{
                "status": "SUCCESS", "response": narration + blocked,
            }}}}))
        elif mode == "empty":
            print(json.dumps({{"event": "result", "result": {{"status": "SUCCESS", "response": ""}}}}))
        elif mode in ("error", "blocked-failed"):
            print(json.dumps({{"event": "result", "result": {{
                "status": "ERROR", "response": report, "error": "execution failed"
            }}}}))
            if mode == "blocked-failed":
                raise SystemExit(1)
        else:
            print(json.dumps({{"event": "result", "result": {{"status": "SUCCESS", "response": report}}}}))
elif mode == "malformed":
    print("not json")
else:
    result = {{"type": "result", "subtype": "success", "is_error": mode in ("error", "blocked-failed"),
              "result": report, "session_id": "test-session", "permission_denials": [],
              "modelUsage": {{"claude-test-model": {{}}}}}}
    if mode == "denied":
        result["permission_denials"] = [{{"tool_name": "Bash"}}]
    print(json.dumps(result))
'''


class LaunchRoleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        base = Path(self.temporary.name).resolve()
        self.root = base / 'source'
        for name in ('shared', 'adapters', 'scripts'):
            shutil.copytree(ROOT / name, self.root / name, ignore=shutil.ignore_patterns('__pycache__'))
        subprocess.run([sys.executable, str(self.root / 'scripts/build.py')], check=True, capture_output=True)
        self.bin = base / 'bin'
        self.bin.mkdir()
        for name in ('codex', 'claude', 'agy'):
            (self.bin / name).write_text(FAKE_CLI.format(python=sys.executable))
            (self.bin / name).chmod(0o755)
        self.record = base / 'record.json'
        self.worktree = base / 'worktree'
        self.worktree.mkdir()
        self.output = base / 'dispatch'
        self.spec = base / 'spec.md'
        self.spec.write_text('## Goal\nDo "this" with $(touch injected) and `backticks`; rm -rf x\n')
        self.base = base

    def launcher(self, package):
        return self.root / f'plugins/dev-team/{package}/skills/orchestrate/scripts/launch_role.py'

    def launch(self, package, host, *extra, role='implementer', mode='ok', model='test-model', expect=0, tz='UTC',
               omit=()):
        arguments = {'--role': role, '--host': host, '--model': model, '--effort': 'high',
                     '--worktree': self.worktree, '--spec': self.spec, '--output-dir': self.output}
        command = [sys.executable, str(self.launcher(package))]
        for key, value in arguments.items():
            if key not in omit:
                command += [key, str(value)]
        environment = {**os.environ, 'PATH': f"{self.bin}{os.pathsep}{os.environ['PATH']}",
                       'FAKE_RECORD': str(self.record), 'FAKE_MODE': mode, 'TZ': tz}
        result = subprocess.run(command + [str(item) for item in extra], capture_output=True, text=True,
                                env=environment, cwd=self.base)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def recorded(self):
        return json.loads(self.record.read_text())

    def shared_role(self, role):
        return (self.root / f'shared/dev-team/roles/{role}.md').read_text()

    def codex_rules(self):
        return (self.root / 'shared/dev-team/skills/orchestrate/references/codex-role-rules.md').read_text()

    def host_role(self, role, host):
        references = self.root / 'shared/dev-team/skills/orchestrate/references'
        return (self.shared_role(role).rstrip() + '\n\n'
                + (references / 'role-rules.md').read_text().rstrip() + '\n\n'
                + (references / f'{host}-role-rules.md').read_text())

    def codex_role(self, role):
        return self.host_role(role, 'codex')

    def test_blocked_report_status_for_both_hosts(self):
        for host in ('codex', 'claude', 'antigravity'):
            for mode, status, exit_code in (
                    ('blocked', 'blocked', 0), ('blocked-markup', 'blocked', 0),
                    ('later-blocked', 'collected', 0), ('blocked-failed', 'failed', 1)):
                with self.subTest(host=host, mode=mode):
                    output = self.base / f'{host}-{mode}'
                    result = self.launch('claude', host, '--output-dir', output,
                                         mode=mode, expect=exit_code)
                    summary = json.loads(result.stdout)
                    self.assertEqual(summary['status'], status)
                    self.assertEqual(json.loads((output / 'dispatch.json').read_text()), summary)

    def earlier_dispatch(self):
        earlier = self.base / 'earlier'
        earlier.mkdir()
        dispatch = dict(role='implementer', host='codex', model='test-model', effort='high',
                        worktree=str(self.worktree))
        (earlier / 'dispatch.json').write_text(json.dumps(dispatch))
        (earlier / 'events.jsonl').write_text(json.dumps(
            dict(type='thread.started', thread_id='earlier-thread')) + '\n')
        return earlier


    def earlier_claude_dispatch(self, role='implementer'):
        earlier = self.base / 'earlier-claude'
        earlier.mkdir()
        dispatch = dict(role=role, host='claude', model='test-model', effort='high',
                        worktree=str(self.worktree))
        (earlier / 'dispatch.json').write_text(json.dumps(dispatch))
        (earlier / 'events.json').write_text(json.dumps(
            dict(type='result', session_id='earlier-session')))
        return earlier

    def test_claude_resume_uses_session_permissions_and_spec_only(self):
        earlier = self.earlier_claude_dispatch()
        settings = self.base / 'claude-settings.json'
        settings.write_text('{"permissions": {"defaultMode": "acceptEdits"}}')
        result = self.launch('codex', 'claude', '--resume', earlier, '--permissions', settings,
                             role='implementer')
        record = self.recorded()
        self.assertEqual(record['args'], [
            '-p', '--resume', 'earlier-session', '--model', 'test-model', '--effort', 'high',
            '--settings', str(settings), '--output-format', 'json'])
        self.assertEqual(record['cwd'], str(self.worktree))
        self.assertEqual(record['stdin'], self.spec.read_text())
        self.assertEqual((self.output / 'handoff.md').read_text(), self.spec.read_text())
        self.assertFalse((self.output / 'role_prompt.md').exists())
        summary = json.loads(result.stdout)
        self.assertEqual(summary['resumed_from'], str(earlier))
        self.assertEqual(summary['session_id'], 'earlier-session')
        self.assertNotIn('thread_id', summary)
        self.assertNotIn('conversation_id', summary)
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)

    def test_claude_resume_keeps_researcher_tool_exclusions(self):
        earlier = self.earlier_claude_dispatch(role='researcher')
        self.launch('claude', 'claude', '--resume', earlier, role='researcher')
        arguments = self.recorded()['args']
        position = arguments.index('--disallowedTools')
        self.assertEqual(arguments[position + 1:position + 4], ['Edit', 'Write', 'NotebookEdit'])
        self.assertNotIn('--append-system-prompt-file', arguments)

    def test_claude_resume_reads_the_last_result_in_an_event_list(self):
        earlier = self.earlier_claude_dispatch()
        (earlier / 'events.json').write_text(json.dumps([
            dict(type='result', session_id='old-session'), None,
            dict(type='result', session_id='last-session'), dict(type='other', session_id='ignored')]))
        result = self.launch('claude', 'claude', '--resume', earlier)
        self.assertEqual(json.loads(result.stdout)['session_id'], 'last-session')
        self.assertIn('last-session', self.recorded()['args'])

    def test_claude_resume_inherits_values_and_project_permissions(self):
        earlier = self.earlier_claude_dispatch()
        settings = self.base / 'claude-settings.json'
        settings.write_text('{"permissions": {"defaultMode": "acceptEdits"}}')
        defaults = self.base / '.dev-team.toml'
        defaults.write_text(f'[permissions]\nclaude = "{settings}"\n')
        for effort in (None, 'medium'):
            with self.subTest(effort=effort):
                self.output = self.base / f'out-{effort}'
                extra = ('--effort', effort) if effort else ()
                result = self.launch('codex', 'claude', '--resume', earlier,
                                     '--project-defaults', defaults, *extra,
                                     omit=('--role', '--host', '--model', '--effort', '--worktree'))
                summary = json.loads(result.stdout)
                expected = json.loads((earlier / 'dispatch.json').read_text())
                if effort:
                    expected['effort'] = effort
                self.assertEqual({key: summary[key] for key in expected}, expected)
                self.assertEqual(summary['session_id'], 'earlier-session')
                arguments = self.recorded()['args']
                self.assertEqual(arguments[arguments.index('--settings') + 1], str(settings))
                self.assertEqual(arguments[arguments.index('--effort') + 1], effort or 'high')

    def test_claude_resume_dry_run_writes_no_files(self):
        earlier = self.earlier_claude_dispatch()
        result = self.launch('claude', 'claude', '--resume', earlier, '--dry-run')
        summary = json.loads(result.stdout)
        self.assertEqual(summary['session_id'], 'earlier-session')
        self.assertEqual(summary['resumed_from'], str(earlier))
        self.assertFalse(self.output.exists())
        self.assertFalse(self.record.exists())

    def test_claude_resume_refuses_invalid_inputs_before_launch(self):
        cases = ('missing-events', 'unreadable-events', 'invalid-json', 'nonobject', 'empty-list',
                 'wrong-type', 'missing-session', 'empty-session', 'numeric-session', 'last-invalid',
                 'role', 'host', 'model', 'worktree', 'same-output')
        for case in cases:
            with self.subTest(case=case):
                earlier = self.base / f'earlier-claude-{case}'
                earlier.mkdir()
                dispatch = dict(role='implementer', host='claude', model='test-model', effort='high',
                                worktree=str(self.worktree))
                if case in dispatch:
                    dispatch[case] = 'changed'
                (earlier / 'dispatch.json').write_text(json.dumps(dispatch))
                events = earlier / 'events.json'
                event = dict(type='result', session_id='earlier-session')
                if case == 'wrong-type':
                    event['type'] = 'other'
                elif case == 'missing-session':
                    del event['session_id']
                elif case == 'empty-session':
                    event['session_id'] = '  '
                elif case == 'numeric-session':
                    event['session_id'] = 1
                if case == 'unreadable-events':
                    events.mkdir()
                elif case != 'missing-events':
                    events.write_text('invalid' if case == 'invalid-json' else
                                      'null' if case == 'nonobject' else
                                      '[]' if case == 'empty-list' else
                                      json.dumps([event, dict(type='result')]) if case == 'last-invalid'
                                      else json.dumps(event))
                output = earlier if case == 'same-output' else self.output
                result = self.launch('claude', 'claude', '--resume', earlier,
                                     '--output-dir', output, expect=2)
                if case in dispatch:
                    self.assertIn(case, result.stderr)
                else:
                    self.assertIn('--resume and --output-dir' if case == 'same-output'
                                  else 'events.json', result.stderr)
                self.assertFalse(self.record.exists())
                self.assertFalse((output / 'handoff.md').exists())
                self.assertFalse((output / 'role_prompt.md').exists())
                if output != earlier:
                    self.assertFalse(output.exists())

    def test_codex_resume_uses_thread_permissions_and_spec_only(self):
        earlier = self.earlier_dispatch()
        permissions = self.base / 'permissions.toml'
        permissions.write_text('sandbox_mode = "danger-full-access"\napproval_policy = "never"\n')
        result = self.launch('claude', 'codex', '--resume', earlier, '--permissions', permissions)
        record = self.recorded()
        self.assertEqual(record['args'], [
            '-c', 'sandbox_mode="danger-full-access"', '-c', 'approval_policy="never"',
            'exec', 'resume', '--model', 'test-model', '-c', 'model_reasoning_effort="high"',
            '--json', '-o', str(self.output / 'report.md'), 'earlier-thread', '-'])
        self.assertEqual(record['cwd'], str(self.worktree))
        self.assertEqual(record['stdin'], self.spec.read_text())
        self.assertEqual((self.output / 'handoff.md').read_text(), self.spec.read_text())
        self.assertFalse((self.output / 'role_prompt.md').exists())
        summary = json.loads(result.stdout)
        self.assertEqual(summary['resumed_from'], str(earlier))
        self.assertEqual(summary['thread_id'], 'earlier-thread')
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)

    def test_codex_resume_dry_run_writes_no_files(self):
        earlier = self.earlier_dispatch()
        result = self.launch('codex', 'codex', '--resume', earlier, '--dry-run')
        self.assertEqual(json.loads(result.stdout)['thread_id'], 'earlier-thread')
        self.assertFalse(self.output.exists())
        self.assertFalse(self.record.exists())

    def test_resume_refuses_invalid_inputs_before_launch(self):
        cases = ('missing-dispatch', 'unreadable-dispatch', 'invalid-dispatch', 'nonobject-dispatch',
                 'missing-events', 'unreadable-events', 'missing-thread', 'empty-thread',
                 'wrong-event', 'invalid-event', 'nonobject-event', 'model',
                 'role', 'host', 'worktree', 'same-output', 'relative', 'empty-path')
        for case in cases:
            with self.subTest(case=case):
                earlier = self.base / f'earlier-{case}'
                earlier.mkdir()
                dispatch = dict(role='implementer', host='codex', model='test-model', effort='high',
                                worktree=str(self.worktree))
                if case in dispatch:
                    dispatch[case] = 'changed'
                metadata = earlier / 'dispatch.json'
                if case != 'missing-dispatch':
                    if case == 'unreadable-dispatch':
                        metadata.mkdir()
                    else:
                        metadata.write_text('invalid' if case == 'invalid-dispatch' else
                                            '[]' if case == 'nonobject-dispatch' else json.dumps(dispatch))
                events = earlier / 'events.jsonl'
                if case == 'unreadable-events':
                    events.mkdir()
                elif case != 'missing-events':
                    event = dict(type='thread.started', thread_id='earlier-thread')
                    if case == 'missing-thread':
                        del event['thread_id']
                    elif case == 'empty-thread':
                        event['thread_id'] = ''
                    elif case == 'wrong-event':
                        event['type'] = 'turn.completed'
                    events.write_text('invalid' if case == 'invalid-event' else
                                      '[]' if case == 'nonobject-event' else json.dumps(event))
                output = earlier if case == 'same-output' else self.output
                resume = 'relative' if case == 'relative' else '' if case == 'empty-path' else earlier
                result = self.launch('claude', 'codex',
                                     '--resume', resume, '--output-dir', output, expect=2)
                self.assertNotIn('unrecognized arguments', result.stderr)
                if case in dispatch:
                    self.assertIn(case, result.stderr)
                self.assertFalse(self.record.exists())
                self.assertFalse((output / 'handoff.md').exists())

    def test_resume_accepts_a_changed_effort(self):
        for host, earlier, flag in (('codex', self.earlier_dispatch, 'model_reasoning_effort="medium"'),
                                    ('antigravity', self.earlier_antigravity_dispatch, 'medium'),
                                    ('claude', self.earlier_claude_dispatch, 'medium')):
            with self.subTest(host=host):
                self.output = self.base / f'out-{host}'
                result = self.launch('claude', host, '--resume', earlier(), '--effort', 'medium')
                self.assertIn(flag, self.recorded()['args'])
                self.assertEqual(json.loads(result.stdout)['effort'], 'medium')

    def test_resume_inherits_omitted_values_from_the_earlier_dispatch(self):
        settings = self.base / 'antigravity.json'
        settings.write_text('{"toolPermission": "always-proceed"}')
        defaults = self.base / '.dev-team.toml'
        defaults.write_text(f'[permissions]\nantigravity = "{settings}"\n')
        earlier = self.earlier_antigravity_dispatch()
        result = self.launch('claude', 'antigravity', '--resume', earlier, '--project-defaults', defaults,
                             omit=('--role', '--host', '--model', '--effort', '--worktree'))
        summary = json.loads(result.stdout)
        self.assertEqual({key: summary[key] for key in ('role', 'host', 'model', 'effort', 'worktree')},
                         json.loads((earlier / 'dispatch.json').read_text()))
        self.assertEqual(summary['conversation_id'], 'earlier-conv')
        self.assertEqual(self.recorded()['args'][:6],
                         ['--settings', str(settings), '--model', 'test-model', '--effort', 'high'])

        self.output = self.base / 'out-medium'
        result = self.launch('claude', 'codex', '--resume', self.earlier_dispatch(), '--effort', 'medium',
                             omit=('--role', '--host', '--model', '--worktree'))
        summary = json.loads(result.stdout)
        self.assertEqual((summary['role'], summary['host'], summary['model'], summary['effort'],
                          summary['worktree']),
                         ('implementer', 'codex', 'test-model', 'medium', str(self.worktree)))
        self.assertEqual(summary['thread_id'], 'earlier-thread')
        self.assertIn('model_reasoning_effort="medium"', self.recorded()['args'])

    def test_resume_refuses_explicit_values_that_differ_from_the_earlier_dispatch(self):
        earlier = self.earlier_dispatch()
        other = self.base / 'other-worktree'
        other.mkdir()
        for flag, value in (('--role', 'reviewer'), ('--host', 'antigravity'), ('--model', 'other-model'),
                            ('--worktree', other)):
            with self.subTest(flag=flag):
                result = self.launch('claude', 'codex', '--resume', earlier, flag, value, expect=2,
                                     omit=('--role', '--host', '--model', '--effort', '--worktree'))
                self.assertIn(flag, result.stderr)
                self.assertFalse(self.record.exists())
                self.assertFalse(self.output.exists())

    def test_resume_refuses_an_earlier_dispatch_without_valid_values_to_inherit(self):
        for index, (field, value) in enumerate((('role', 'unknown'), ('host', 'unknown'),
                                                ('model', 'two words'), ('effort', None),
                                                ('worktree', 'relative'))):
            with self.subTest(field=field, value=value):
                earlier = self.base / f'earlier-bad-{index}'
                earlier.mkdir()
                dispatch = dict(role='implementer', host='codex', model='test-model', effort='high',
                                worktree=str(self.worktree))
                dispatch[field] = value
                (earlier / 'dispatch.json').write_text(json.dumps(dispatch))
                (earlier / 'events.jsonl').write_text(json.dumps(
                    dict(type='thread.started', thread_id='earlier-thread')) + '\n')
                result = self.launch('claude', 'codex', '--resume', earlier, expect=2,
                                     omit=('--role', '--host', '--model', '--effort', '--worktree'))
                self.assertIn(field, result.stderr)
                if field == 'effort':
                    self.assertIn('Give --effort', result.stderr)
                else:
                    self.assertNotIn('Give --', result.stderr)
                self.assertFalse(self.record.exists())
                if field == 'effort':
                    self.output = self.base / 'out-effort'
                    result = self.launch('claude', 'codex', '--resume', earlier, '--effort', 'medium',
                                         omit=('--role', '--host', '--model', '--worktree'))
                    self.assertEqual(json.loads(result.stdout)['effort'], 'medium')
                    self.assertIn('model_reasoning_effort="medium"', self.recorded()['args'])
                    self.record.unlink()

    def test_resume_path_error_names_the_earlier_output_directory(self):
        for value in ('019abc-thread-id', str(self.base / 'absent')):
            with self.subTest(value=value):
                result = self.launch('claude', 'codex', '--resume', value, expect=2)
                self.assertIn('--output-dir directory of an earlier dispatch', result.stderr)
                self.assertFalse(self.record.exists())

    def test_each_dispatch_value_is_required_without_resume(self):
        for flag in ('--role', '--host', '--model', '--effort', '--worktree'):
            with self.subTest(flag=flag):
                result = self.launch('claude', 'codex', expect=2, omit=(flag,))
                self.assertIn(f'required without --resume: {flag}', result.stderr)
                self.assertFalse(self.record.exists())
                self.assertFalse(self.output.exists())

    def test_launcher_matches_generated_rules_for_each_source_and_destination(self):
        for package in ('claude', 'codex', 'antigravity'):
            for host in ('claude', 'codex', 'antigravity'):
                for role in ('implementer', 'researcher', 'reviewer'):
                    with self.subTest(package=package, host=host, role=role):
                        output = self.base / f'{package}-{host}-{role}'
                        self.launch(package, host, '--output-dir', output, role=role)
                        body = (output / 'role_prompt.md').read_text()
                        self.assertEqual(body, self.host_role(role, host))
                        if host == 'codex':
                            native = self.root / f'plugins/dev-team/codex/agents/dev-team-{role}.toml'
                            self.assertEqual(body, tomllib.loads(native.read_text())['developer_instructions'])
                        else:
                            native = self.root / f'plugins/dev-team/{host}/agents/{role}.md'
                            self.assertEqual(body, native.read_text().split('---', 2)[2].lstrip())

    def test_missing_or_empty_rules_are_usage_errors(self):
        references = self.launcher('claude').parents[1] / 'references'
        for filename in ('role-rules.md', 'codex-role-rules.md', 'claude-role-rules.md', 'antigravity-role-rules.md'):
            rules = references / filename
            original = rules.read_text()
            for host in ('codex', 'claude', 'antigravity'):
                for content in (None, ' \n'):
                    with self.subTest(filename=filename, host=host, content=content):
                        if content is None:
                            rules.unlink()
                        else:
                            rules.write_text(content)
                        self.launch('claude', host, expect=2)
                        self.assertFalse(self.output.exists())
                        self.assertFalse(self.record.exists())
                        rules.write_text(original)

    def test_launcher_uses_adapter_rule_filename(self):
        adapter = self.root / 'adapters/claude.toml'
        adapter.write_text(adapter.read_text().replace('claude-role-rules.md', 'custom-rules.md'))
        references = self.root / 'shared/dev-team/skills/orchestrate/references'
        rules = '# Custom runtime\n\n## Waiting\n\nUse the custom host wait tool.\n'
        (references / 'custom-rules.md').write_text(rules)
        subprocess.run([sys.executable, str(self.root / 'scripts/build.py')], check=True, capture_output=True)
        self.launch('codex', 'claude')
        body = (self.output / 'role_prompt.md').read_text()
        self.assertTrue(body.endswith('\n\n' + rules))
        self.assertNotIn(self.codex_rules().strip(), body)

    def test_codex_launch_from_claude_package_passes_authorized_permissions_and_collects_report(self):
        permissions = self.base / 'codex-permissions.toml'
        permissions.write_text('sandbox_mode = "danger-full-access"\napproval_policy = "never"\nmodel = "ignored"\n')
        result = self.launch('claude', 'codex', '--permissions', permissions)
        record = self.recorded()
        self.assertEqual(record['name'], 'codex')
        self.assertEqual(record['args'], [
            '-c', 'sandbox_mode="danger-full-access"', '-c', 'approval_policy="never"',
            'exec', '-C', str(self.worktree), '--model', 'test-model',
            '-c', 'model_reasoning_effort="high"', '--json', '-o', str(self.output / 'report.md'), '-'])
        # The handoff is data: it reaches stdin unchanged and no shell reads it.
        self.assertIn(self.shared_role('implementer').rstrip(), record['stdin'])
        self.assertTrue(record['stdin'].endswith(self.spec.read_text()))
        self.assertFalse((self.worktree / 'injected').exists())
        self.assertFalse((self.base / 'injected').exists())
        summary = json.loads(result.stdout)
        self.assertEqual(summary['status'], 'collected')
        self.assertEqual(summary['permissions']['settings'],
                         {'sandbox_mode': 'danger-full-access', 'approval_policy': 'never'})
        self.assertEqual(summary['permissions']['ignored_keys'], ['model'])
        self.assertEqual((self.output / 'report.md').read_text(), 'codex final report\n')
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)
        # The resolved settings are visible before the launch.
        self.assertIn('danger-full-access', result.stderr)

    def test_codex_launch_without_permission_file_adds_no_permission_overrides(self):
        self.launch('claude', 'codex')
        arguments = self.recorded()['args']
        self.assertEqual(arguments[0], 'exec')
        self.assertFalse(any('sandbox_mode' in item or 'approval_policy' in item for item in arguments))

    def test_project_defaults_name_the_permission_file_of_the_host(self):
        codex = self.base / 'codex.toml'
        codex.write_text('sandbox_mode = "danger-full-access"\napproval_policy = "on-request"\n')
        defaults = self.base / '.dev-team.toml'
        defaults.write_text(f'[roles.reviewer]\nhost = "codex"\n\n[permissions]\ncodex = "{codex}"\n')
        result = self.launch('claude', 'codex', '--project-defaults', defaults)
        self.assertEqual(self.recorded()['args'][:5], ['-c', 'sandbox_mode="danger-full-access"',
                                                       '-c', 'approval_policy="on-request"', 'exec'])
        self.assertEqual(json.loads(result.stdout)['permissions']['source'], str(codex))
        # --permissions has priority over the table.
        chosen = self.base / 'chosen.toml'
        chosen.write_text('sandbox_mode = "workspace-write"\n')
        shutil.rmtree(self.output)
        self.launch('claude', 'codex', '--permissions', chosen, '--project-defaults', defaults)
        self.assertEqual(self.recorded()['args'][:3], ['-c', 'sandbox_mode="workspace-write"', 'exec'])

    def test_project_defaults_without_an_entry_for_the_host_add_no_overrides(self):
        defaults = self.base / '.dev-team.toml'
        defaults.write_text('[roles.reviewer]\nhost = "codex"\n')
        self.launch('claude', 'codex', '--project-defaults', defaults)
        self.assertEqual(self.recorded()['args'][0], 'exec')

    def test_invalid_project_defaults_stop_before_launch(self):
        defaults = self.base / '.dev-team.toml'
        for content in ('permissions = "x"\n', '[permissions]\ngemini = "/x"\n',
                        '[permissions]\ncodex = "relative.toml"\n', '[permissions]\ncodex = 1\n',
                        f'[permissions]\ncodex = "{self.base / "absent.toml"}"\n', '[permissions\n'):
            with self.subTest(content=content):
                defaults.write_text(content)
                self.launch('claude', 'codex', '--project-defaults', defaults, expect=2)
                self.assertFalse(self.record.exists())
        for value in (self.base / 'absent.toml', ''):
            self.launch('claude', 'codex', '--project-defaults', value, expect=2)

    def test_invalid_permission_file_stops_before_launch(self):
        for name, content in (('type.toml', 'sandbox_mode = true\n'), ('syntax.toml', 'sandbox_mode = \n')):
            with self.subTest(name=name):
                permissions = self.base / name
                permissions.write_text(content)
                self.launch('claude', 'codex', '--permissions', permissions, expect=2)
                self.assertFalse(self.record.exists())
                self.assertFalse(self.output.exists())
        self.launch('claude', 'codex', '--permissions', self.base / 'absent.toml', expect=2)
        settings = self.base / 'settings.json'
        settings.write_text('[]')
        self.launch('codex', 'claude', '--permissions', settings, expect=2)
        self.assertFalse(self.record.exists())

    def test_claude_launch_from_codex_package_transfers_role_and_collects_result(self):
        settings = self.base / 'claude-settings.json'
        settings.write_text('{"permissions": {"defaultMode": "acceptEdits"}}')
        result = self.launch('codex', 'claude', '--permissions', settings)
        record = self.recorded()
        role_prompt = self.output / 'role_prompt.md'
        self.assertEqual(record['args'], [
            '-p', '--append-system-prompt-file', str(role_prompt), '--model', 'test-model',
            '--effort', 'high', '--settings', str(settings), '--output-format', 'json'])
        self.assertEqual(record['cwd'], str(self.worktree))
        self.assertEqual(record['stdin'], self.spec.read_text())
        self.assertEqual(role_prompt.read_text(), self.host_role('implementer', 'claude'))
        self.assertEqual((self.output / 'report.md').read_text(), 'claude final report')
        summary = json.loads(result.stdout)
        self.assertEqual(summary['status'], 'collected')
        self.assertEqual(summary['reported_models'], ['claude-test-model'])

    def test_dry_run_prints_the_command_and_writes_nothing(self):
        result = self.launch('claude', 'codex', '--dry-run')
        summary = json.loads(result.stdout)
        self.assertEqual(summary['status'], 'dry-run')
        self.assertEqual(summary['command'][:2], ['codex', 'exec'])
        self.assertFalse(self.record.exists())
        self.assertFalse(self.output.exists())
        # The same output directory stays usable for the real launch.
        self.launch('claude', 'codex')

    def test_claude_researcher_keeps_editing_tool_exclusions(self):
        self.launch('claude', 'claude', role='researcher')
        self.assertEqual((self.output / 'role_prompt.md').read_text(), self.host_role('researcher', 'claude'))
        arguments = self.recorded()['args']
        position = arguments.index('--disallowedTools')
        self.assertEqual(arguments[position + 1:position + 4], ['Edit', 'Write', 'NotebookEdit'])
        self.launch('claude', 'claude', '--output-dir', self.base / 'second')
        self.assertNotIn('--disallowedTools', self.recorded()['args'])

    def test_codex_usage_limit_with_date(self):
        summary = json.loads(self.launch('codex', 'codex', mode='failure-date', expect=1).stdout)
        self.assertEqual(summary['cause'], 'usage_limit')
        self.assertEqual(summary['error'],
                         'You’ve hit your usage limit. ... try again at Dec 1st, 2026 12:50 AM.')
        self.assertEqual(summary['retry_at'], '2026-12-01T00:50:00+00:00')
        self.assertTrue(any('usage_limit' in reason for reason in summary['reasons']))
        self.assertTrue(any('exit status is 1' in reason for reason in summary['reasons']))
        self.assertTrue(any('missing or empty' in reason for reason in summary['reasons']))
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)

    def test_codex_usage_limit_uses_local_time_zone(self):
        summary = json.loads(self.launch('codex', 'codex', mode='failure-date',
                                         expect=1, tz='Etc/GMT+5').stdout)
        self.assertEqual(summary['retry_at'], '2026-12-01T05:50:00+00:00')

    def test_codex_usage_limit_with_time(self):
        before = datetime.now(timezone.utc)
        summary = json.loads(self.launch('codex', 'codex', mode='failure-time', expect=1).stdout)
        after = datetime.now(timezone.utc)
        candidates = []
        for now in (before, after):
            retry = now.replace(hour=19, minute=48, second=0, microsecond=0)
            if retry <= now:
                retry += timedelta(days=1)
            candidates.append(retry.isoformat())
        self.assertEqual(summary['cause'], 'usage_limit')
        self.assertEqual(summary['error'], 'You’ve hit your usage limit. ... try again at 7:48 PM.')
        self.assertIn(summary['retry_at'], candidates)

    def test_codex_output_limit(self):
        summary = json.loads(self.launch('codex', 'codex', mode='failure-tokens', expect=1).stdout)
        self.assertEqual(summary['cause'], 'max_output_tokens')
        self.assertEqual(summary['error'], 'Incomplete response returned, reason: max_output_tokens')
        self.assertNotIn('retry_at', summary)

    def test_codex_usage_limit_with_unparseable_time(self):
        summary = json.loads(self.launch('codex', 'codex', mode='failure-unparseable', expect=1).stdout)
        self.assertEqual(summary['cause'], 'usage_limit')
        self.assertEqual(summary['error'], 'You’ve hit your usage limit. ... try again at unknown.')
        self.assertIsNone(summary['retry_at'])

    def test_codex_other_failure_uses_error_event(self):
        summary = json.loads(self.launch('codex', 'codex', mode='failure-other', expect=1).stdout)
        self.assertEqual(summary['cause'], 'other')
        self.assertEqual(summary['error'], 'Connection failed')
        self.assertNotIn('retry_at', summary)

    def test_codex_failure_after_invalid_utf8(self):
        result = self.launch('codex', 'codex', mode='invalid-utf8', expect=1)
        summary = json.loads(result.stdout)
        self.assertEqual(summary['cause'], 'other')
        self.assertEqual(summary['error'], 'Connection failed')
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)

    def test_codex_success_with_usage_limit_in_spec(self):
        self.spec.write_text('## Goal\nExplain the usage limit.\n')
        summary = json.loads(self.launch('codex', 'codex').stdout)
        for key in ('cause', 'error', 'retry_at'):
            self.assertNotIn(key, summary)

    def test_incomplete_results_fail_with_a_reason(self):
        cases = (('claude', 'denied', 'permission denial'), ('claude', 'error', 'not a success'),
                 ('claude', 'malformed', 'malformed'), ('claude', 'exit3', 'exit status is 3'),
                 ('codex', 'exit3', 'exit status is 3'), ('codex', 'empty', 'missing or empty'))
        for number, (host, mode, reason) in enumerate(cases):
            with self.subTest(host=host, mode=mode):
                result = self.launch('claude', host, '--output-dir', self.base / f'case-{number}', mode=mode, expect=1)
                summary = json.loads(result.stdout)
                self.assertEqual(summary['status'], 'failed')
                self.assertTrue(any(reason in item for item in summary['reasons']), summary['reasons'])

    def test_missing_cli_is_a_failed_dispatch(self):
        (self.bin / 'codex').unlink()
        environment = {'PATH': str(self.bin), 'FAKE_RECORD': str(self.record)}
        result = subprocess.run(
            [sys.executable, str(self.launcher('claude')), '--role', 'reviewer', '--host', 'codex',
             '--model', 'm', '--effort', 'high', '--worktree', str(self.worktree), '--spec', str(self.spec),
             '--output-dir', str(self.output)], capture_output=True, text=True, env=environment)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('cannot start codex', json.loads(result.stdout)['reasons'][0])

    def test_arguments_that_are_not_valid_stop_before_launch(self):
        inside = self.worktree / 'dispatch'
        relative = Path('relative-dispatch')
        self.launch('claude', 'codex', '--output-dir', inside, expect=2)
        self.launch('claude', 'codex', '--output-dir', self.worktree, expect=2)
        self.launch('claude', 'codex', '--output-dir', relative, expect=2)
        self.launch('claude', 'codex', '--worktree', self.base / 'absent', expect=2)
        self.launch('claude', 'codex', '--spec', self.base / 'absent.md', expect=2)
        for model in ('--dangerously-bypass-approvals-and-sandbox', 'two words', ''):
            with self.subTest(model=model):
                self.launch('claude', 'codex', f'--model={model}', expect=2)
        self.assertFalse(self.record.exists())
        self.assertFalse(inside.exists())

    def test_spec_that_names_the_report_file_stops_before_launch(self):
        # A Codex role that wrote the -o file made codex exec exit 1 after complete work (issue #41).
        link = self.base / 'dispatch-link'
        link.symlink_to(self.output, target_is_directory=True)
        for output, named in ((self.output, self.output), (link, link), (link, self.output)):
            with self.subTest(output=output, named=named):
                self.spec.write_text(f'## Dispatch\n- Report destination: {named / "report.md"}\n')
                for host in ('codex', 'claude', 'antigravity'):
                    result = self.launch('claude', host, '--output-dir', output, expect=2)
                    self.assertIn('report file of the launcher', result.stderr)
        self.assertFalse(self.record.exists())
        self.assertFalse(self.output.exists())
        self.spec.write_text('## Dispatch\n- Report destination: final message\n')
        self.launch('claude', 'codex')

    def test_earlier_dispatch_files_are_not_replaced(self):
        self.launch('claude', 'codex')
        report = (self.output / 'report.md').read_text()
        self.record.unlink()
        result = self.launch('claude', 'codex', expect=2)
        self.assertIn('earlier dispatch', result.stderr)
        self.assertFalse(self.record.exists())
        self.assertEqual((self.output / 'report.md').read_text(), report)

    def test_input_files_that_cannot_be_read_stop_before_launch(self):
        self.spec.write_bytes(b'\xff\xfe not UTF-8')
        result = self.launch('claude', 'codex', expect=2)
        self.assertNotIn('Traceback', result.stderr)
        self.spec.write_text('valid spec\n')
        blocked = self.base / 'a-file'
        blocked.write_text('not a directory')
        for output in (blocked, blocked / 'child'):
            with self.subTest(output=output):
                result = self.launch('claude', 'codex', '--output-dir', output, expect=2)
                self.assertNotIn('Traceback', result.stderr)
        self.assertFalse(self.record.exists())
        self.assertEqual(blocked.read_text(), 'not a directory')

    def test_links_do_not_get_around_the_path_checks(self):
        link = self.base / 'link-to-worktree'
        link.symlink_to(self.worktree, target_is_directory=True)
        self.launch('claude', 'codex', '--output-dir', link / 'out', expect=2)
        self.assertFalse((self.worktree / 'out').exists())
        outside = self.base / 'outside.md'
        self.output.mkdir()
        (self.output / 'report.md').symlink_to(outside)
        result = self.launch('claude', 'codex', expect=2)
        self.assertIn('earlier dispatch', result.stderr)
        self.assertFalse(outside.exists())
        self.assertFalse(self.record.exists())

    def test_termination_signal_reaches_the_destination_cli(self):
        environment = {**os.environ, 'PATH': f"{self.bin}{os.pathsep}{os.environ['PATH']}",
                       'FAKE_RECORD': str(self.record), 'FAKE_MODE': 'sleep'}
        process = subprocess.Popen(
            [sys.executable, str(self.launcher('claude')), '--role', 'reviewer', '--host', 'codex',
             '--model', 'm', '--effort', 'high', '--worktree', str(self.worktree), '--spec', str(self.spec),
             '--output-dir', str(self.output)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, env=environment)
        self.addCleanup(process.kill)
        deadline = time.monotonic() + 30
        while not self.record.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(self.record.exists(), 'the stand-in CLI did not start')
        process.send_signal(signal.SIGTERM)
        stdout, _ = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 1)
        summary = json.loads(stdout)
        self.assertEqual(summary['status'], 'failed')
        self.assertEqual(summary['exit_status'], -signal.SIGTERM)
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)

    def test_launcher_works_from_the_manual_codex_installation(self):
        project = self.base / 'project'
        project.mkdir()
        subprocess.run([sys.executable, str(self.root / 'scripts/install_codex.py'), '--project', str(project)],
                       check=True, capture_output=True)
        launcher = project / '.agents/skills/orchestrate/scripts/launch_role.py'
        environment = {**os.environ, 'PATH': f"{self.bin}{os.pathsep}{os.environ['PATH']}",
                       'FAKE_RECORD': str(self.record)}
        result = subprocess.run(
            [sys.executable, str(launcher), '--role', 'researcher', '--host', 'codex', '--model', 'm',
             '--effort', 'high', '--worktree', str(self.worktree), '--spec', str(self.spec),
             '--output-dir', str(self.output)], capture_output=True, text=True, env=environment)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.output / 'role_prompt.md').read_text(), self.codex_role('researcher'))

    def earlier_antigravity_dispatch(self):
        earlier = self.base / 'earlier-agy'
        earlier.mkdir()
        dispatch = dict(role='implementer', host='antigravity', model='test-model', effort='high',
                        worktree=str(self.worktree))
        (earlier / 'dispatch.json').write_text(json.dumps(dispatch))
        (earlier / 'events.jsonl').write_text(json.dumps(
            dict(event='init', conversation_id='earlier-conv', init=dict(model='agy-test-model'))) + '\n')
        return earlier

    def test_antigravity_launch_passes_settings_encodes_input_and_collects_report(self):
        settings = self.base / 'antigravity-settings.json'
        settings.write_text('{"enableTerminalSandbox": false, "toolPermission": "always-proceed"}')
        result = self.launch('claude', 'antigravity', '--permissions', settings)
        record = self.recorded()
        self.assertEqual(record['name'], 'agy')
        self.assertEqual(record['args'], [
            '--settings', str(settings), '--model', 'test-model', '--effort', 'high',
            '--input-format', 'stream-json', '--output-format', 'stream-json'])
        self.assertEqual(record['cwd'], str(self.worktree))
        handoff = (self.output / 'handoff.md').read_text()
        self.assertIn(self.host_role('implementer', 'antigravity').rstrip(), handoff)
        self.assertTrue(handoff.endswith(self.spec.read_text()))
        encoded = (self.output / 'input.jsonl').read_text()
        self.assertEqual(record['stdin'], encoded)
        self.assertEqual(json.loads(encoded), {'event': 'user', 'message': {'content': handoff}})
        self.assertEqual((self.output / 'report.md').read_text(), 'antigravity final report')
        summary = json.loads(result.stdout)
        self.assertEqual(summary['status'], 'collected')
        self.assertEqual(summary['reported_models'], ['agy-test-model'])
        self.assertEqual(summary['files']['input'], str(self.output / 'input.jsonl'))
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)

    def test_antigravity_project_defaults_and_invalid_settings(self):
        settings = self.base / 'antigravity.json'
        settings.write_text('{"toolPermission": "always-proceed"}')
        defaults = self.base / '.dev-team.toml'
        defaults.write_text(f'[permissions]\nantigravity = "{settings}"\n')
        result = self.launch('antigravity', 'antigravity', '--project-defaults', defaults)
        self.assertEqual(self.recorded()['args'][:2], ['--settings', str(settings)])
        self.assertEqual(json.loads(result.stdout)['permissions']['source'], str(settings))
        self.record.unlink()
        for bad in ('[]', '{invalid'):
            with self.subTest(bad=bad):
                bad_file = self.base / 'bad.json'
                bad_file.write_text(bad)
                self.launch('antigravity', 'antigravity', '--permissions', bad_file,
                            '--output-dir', self.base / 'bad-out', expect=2)
                self.assertFalse(self.record.exists())

    def test_antigravity_dry_run_writes_no_files(self):
        result = self.launch('antigravity', 'antigravity', '--dry-run')
        summary = json.loads(result.stdout)
        self.assertEqual(summary['status'], 'dry-run')
        self.assertEqual(summary['command'][0], 'agy')
        self.assertFalse(self.output.exists())
        self.assertFalse(self.record.exists())

    def test_antigravity_resume_uses_conversation_id_and_spec_only(self):
        earlier = self.earlier_antigravity_dispatch()
        settings = self.base / 'antigravity-settings.json'
        settings.write_text('{"enableTerminalSandbox": false, "toolPermission": "always-proceed"}')
        result = self.launch('antigravity', 'antigravity', '--resume', earlier, '--permissions', settings)
        record = self.recorded()
        self.assertEqual(record['args'], [
            '--settings', str(settings), '--model', 'test-model', '--effort', 'high',
            '--resume', 'earlier-conv', '--input-format', 'stream-json', '--output-format', 'stream-json'])
        self.assertEqual(record['cwd'], str(self.worktree))
        self.assertEqual((self.output / 'handoff.md').read_text(), self.spec.read_text())
        self.assertEqual(json.loads((self.output / 'input.jsonl').read_text()),
                         {'event': 'user', 'message': {'content': self.spec.read_text()}})
        self.assertFalse((self.output / 'role_prompt.md').exists())
        summary = json.loads(result.stdout)
        self.assertEqual(summary['resumed_from'], str(earlier))
        self.assertEqual(summary['conversation_id'], 'earlier-conv')
        self.assertNotIn('thread_id', summary)
        self.assertEqual(json.loads((self.output / 'dispatch.json').read_text()), summary)

    def test_antigravity_resume_refuses_invalid_inputs_before_launch(self):
        cases = ('missing-conversation', 'empty-conversation', 'wrong-event',
                 'model', 'role', 'host', 'worktree', 'same-output')
        for case in cases:
            with self.subTest(case=case):
                earlier = self.base / f'earlier-agy-{case}'
                earlier.mkdir()
                dispatch = dict(role='implementer', host='antigravity', model='test-model', effort='high',
                                worktree=str(self.worktree))
                if case in dispatch:
                    dispatch[case] = 'changed'
                (earlier / 'dispatch.json').write_text(json.dumps(dispatch))
                event = dict(event='init', conversation_id='earlier-conv', init=dict(model='agy-test-model'))
                if case == 'missing-conversation':
                    del event['conversation_id']
                elif case == 'empty-conversation':
                    event['conversation_id'] = '  '
                elif case == 'wrong-event':
                    event['event'] = 'result'
                (earlier / 'events.jsonl').write_text(json.dumps(event) + '\n')
                output = earlier if case == 'same-output' else self.output
                self.launch('antigravity', 'antigravity', '--resume', earlier,
                            '--output-dir', output, expect=2)
                self.assertFalse(self.record.exists())
                self.assertFalse((output / 'input.jsonl').exists())

    def test_antigravity_incomplete_results_fail_with_a_reason(self):
        cases = (
            ('error', 'not a success'),
            ('bare-error', 'not a success'),
            ('denied', 'permission denial'),
            ('malformed', 'no result object'),
            ('empty', 'missing or empty'),
            ('exit3', 'exit status is 3'),
        )
        for number, (mode, reason) in enumerate(cases):
            with self.subTest(mode=mode):
                result = self.launch('antigravity', 'antigravity',
                                     '--output-dir', self.base / f'agy-case-{number}',
                                     mode=mode, expect=1)
                summary = json.loads(result.stdout)
                self.assertEqual(summary['status'], 'failed')
                self.assertTrue(any(reason in item for item in summary['reasons']), summary['reasons'])

    def test_antigravity_uses_last_agent_response_step_when_result_includes_narration(self):
        result = self.launch('antigravity', 'antigravity', mode='narration-blocked')
        summary = json.loads(result.stdout)
        self.assertEqual(summary['status'], 'blocked')
        self.assertEqual((self.output / 'report.md').read_text(), 'Result: blocked: need owner approval\n')


if __name__ == '__main__':
    unittest.main()

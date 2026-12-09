from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = Path('shared/dev-team/skills/bootstrap')


def paragraphs(text: str) -> set[str]:
    """Split text into paragraphs. Remove blockquote marks and line wrapping."""
    result = set()
    for block in re.split(r'\n\s*\n', text):
        lines = [re.sub(r'^\s*>\s?', '', line) for line in block.splitlines()]
        result.add(' '.join(' '.join(lines).split()))
    return result


def setup_text(readme: str) -> set[str]:
    start = readme.index('## Project setup')
    end = readme.index('\n## ', start + 1)
    # Quoted paragraphs only: they hold the Load lines and the wait rule.
    quoted = [b for b in re.split(r'\n\s*\n', readme[start:end]) if b.lstrip().startswith('>')]
    return paragraphs('\n\n'.join(quoted))


class BootstrapTests(unittest.TestCase):
    def test_readme_setup_text_equals_reference(self):
        reference = (ROOT / SKILL / 'references/project-setup.md').read_text()
        expected = setup_text((ROOT / 'README.md').read_text())
        self.assertEqual(len(expected), 3)
        self.assertLessEqual(expected, paragraphs(reference))

    def test_current_wait_rule_has_shared_goal_and_each_adapter(self):
        reference = (ROOT / SKILL / 'references/project-setup.md').read_text()
        current = reference.split('## Wait rule\n', 1)[1].split('## Known versions', 1)[0]
        rules = ROOT / 'shared/dev-team/skills/orchestrate/references/role-rules.md'
        goal = rules.read_text().split('## Waiting\n', 1)[1].strip()
        self.assertIn(goal, current)
        hosts = {'codex': 'Codex', 'claude': 'Claude Code', 'antigravity': 'Antigravity'}
        for adapter in (ROOT / 'adapters').glob('*.toml'):
            host = hosts.get(adapter.stem, adapter.stem)
            self.assertIn(host + ':', current, adapter.stem)
            config = tomllib.loads(adapter.read_text())
            self.assertTrue(config['role_rules'])
        self.assertIn('`AGENTS.md`, `AGENTS.override.md` or `CLAUDE.md`', current)
        self.assertIn('An import block keeps only `@AGENTS.md`.', current)

    def test_previous_wait_block_is_known_and_has_an_upgrade_rule(self):
        reference = (ROOT / SKILL / 'references/project-setup.md').read_text()
        known = reference.split('## Known versions', 1)[1]
        old = (
            'For long-running commands and subagents, start the work once. '
            'If Codex sends a completion notification, wait for it before checking. '
            'Otherwise, prefer a blocking wait. For background commands, keep the session ID '
            'and call `write_stdin` with empty input and the longest supported `yield_time_ms`. '
            'For commands that run to completion, set `timeout_ms` long enough to finish. '
            'For subagents, use `wait_agent` with a timeout of several minutes. '
            'Use the wait tools in place of `sleep` or repeated log reads. '
            'Collect the final output and exit status. Confirm that the tool call succeeded '
            'before you report a task, wait or notification.'
        )
        self.assertIn(old, known)
        self.assertNotIn(old, reference.split('## Known versions', 1)[0])
        self.assertIn('Version 2. The Load lines were the same as in Version 3.', known)
        v3_load = (
            'In the main session, load `/dev-team:orchestrate` (`$orchestrate` in Codex) '
            'before the first edit of each task that ends in a PR. A dev-team role follows '
            'its role prompt instead.'
        )
        self.assertIn('Version 3.', known)
        self.assertIn(v3_load, known)
        self.assertNotIn(v3_load, reference.split('## Known versions', 1)[0])
        scenarios = (ROOT / SKILL / 'references/scenarios.md').read_text()
        row = next(line for line in scenarios.splitlines() if 'text equal to a known version' in line)
        self.assertIn('Replace the contents with the current text.', row)
        self.assertIn('keep the wait rule in the new block.', row)
        self.assertIn('If the plan includes the wait rule, put it in each block.', scenarios)

    def test_drifted_word_is_detected(self):
        reference = (ROOT / SKILL / 'references/project-setup.md').read_text()
        readme = (ROOT / 'README.md').read_text().replace('before the first edit', 'before each edit', 1)
        self.assertFalse(setup_text(readme) <= paragraphs(reference))

    def test_skill_is_user_invoked_only(self):
        text = (ROOT / SKILL / 'SKILL.md').read_text()
        front = text.split('---')[1]
        self.assertIn('name: bootstrap\n', front)
        self.assertIn('disable-model-invocation: true\n', front)
        yaml = (ROOT / SKILL / 'agents/openai.yaml').read_text()
        self.assertIn('allow_implicit_invocation: false', yaml)

    def test_built_packages_match_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'source'
            for name in ('shared', 'adapters', 'scripts'):
                shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns('__pycache__'))
            result = subprocess.run([sys.executable, str(root / 'scripts/build.py')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            sources = [p for p in (root / SKILL).rglob('*') if p.is_file()]
            self.assertTrue(any(p.name == 'SKILL.md' for p in sources))
            self.assertTrue(any(p.parent.name == 'references' for p in sources))
            for host in ('claude', 'codex', 'antigravity'):
                for source in sources:
                    built = root / 'plugins/dev-team' / host / 'skills/bootstrap' / source.relative_to(root / SKILL)
                    self.assertEqual(built.read_bytes(), source.read_bytes(), str(built))

    def test_skill_files_have_no_links_outside_plugin_root(self):
        link = re.compile(r'\]\(([^)#]+)')
        for path in (ROOT / SKILL).rglob('*.md'):
            for target in link.findall(path.read_text()):
                if '://' in target:
                    continue
                resolved = (path.parent / target).resolve()
                self.assertTrue(resolved.is_relative_to(ROOT / 'shared/dev-team'), f'{path}: {target}')

    def test_sibling_skills_exist_in_both_host_packages(self):
        text = (ROOT / SKILL / 'references/scenarios.md').read_text()
        names = set(re.findall(r'`\.\./([a-z-]+)/SKILL\.md`', text))
        self.assertEqual(names, {'orchestrate', 'writing-for-agents'})
        for host in ('claude', 'codex', 'antigravity'):
            for name in names:
                path = ROOT / 'plugins/dev-team' / host / 'skills/bootstrap' / '..' / name / 'SKILL.md'
                self.assertTrue(path.resolve().is_file(), str(path))

if __name__ == '__main__':
    unittest.main()

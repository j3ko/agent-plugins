from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'shared/dev-team/skills/orchestrate/scripts/check_fail_without_change.py'


class CheckFailWithoutChangeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        self.git('init', '-q')
        self.git('config', 'user.name', 'Test User')
        self.git('config', 'user.email', 'test@example.com')
        self.git('config', 'commit.gpgsign', 'false')
        self.write('source.py', 'VALUE = 1\n')
        self.write('tests/test_value.py', 'import unittest\n')
        self.commit()
        self.base = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.repo), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'test: add fixture')

    def change(self, assertion='self.assertEqual(source.VALUE, 2)', module='source'):
        self.write('source.py', 'VALUE = 2\n')
        self.write('tests/test_value.py',
                   f'import unittest\nimport {module}\n\n'
                   f'class ValueTest(unittest.TestCase):\n'
                   f'    def test_value(self):\n        {assertion}\n')
        self.commit()

    def snapshot(self):
        return (self.git('status', '--porcelain=v1', '--untracked-files=all'),
                self.git('rev-parse', 'HEAD'), self.git('worktree', 'list', '--porcelain'))

    def check(self, expected, extra=(), command=None):
        self.write('caller-only.txt', 'Keep this file.\n')
        self.write('source.py', 'VALUE = 99\n')
        self.git('add', 'source.py')
        self.write('source.py', 'VALUE = 100\n')
        before = self.snapshot()
        content = (self.repo / 'source.py').read_bytes()
        result = subprocess.run(
            [sys.executable, str(SCRIPT), '--repo', str(self.repo), '--base', self.base,
             '--head', 'HEAD', '--test-path', 'tests', *extra, '--',
             *(command or [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'])],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual((self.repo / 'source.py').read_bytes(), content)
        data = json.loads(result.stdout)
        self.assertEqual(data['head'], self.git('rev-parse', 'HEAD'))
        return data

    def test_new_behavior_fails_without_change(self):
        self.change()
        data = self.check(0)
        self.assertEqual(data['verdict'], 'pass')
        self.assertEqual(data['reverted'], ['source.py'])
        self.assertEqual(data['test_files'], ['tests/test_value.py'])
        self.assertEqual(data['with_change']['exit'], 0)
        self.assertNotEqual(data['without_change']['exit'], 0)
        self.assertIn('AssertionError', '\n'.join(data['without_change']['tail']))

    def test_test_passes_without_change(self):
        self.change('self.assertGreater(source.VALUE, 0)')
        data = self.check(1)
        self.assertEqual(data['verdict'], 'fail')
        self.assertIn('tests pass without the change', data['reasons'])

    def test_test_fails_with_change(self):
        self.change('self.assertEqual(source.VALUE, 3)')
        data = self.check(1)
        self.assertIn('tests fail with the change', data['reasons'])

    def test_added_source_is_deleted(self):
        self.change('self.assertEqual(added.VALUE, 2)', module='added')
        self.write('added.py', 'VALUE = 2\n')
        self.commit()
        data = self.check(0)
        self.assertIn('added.py', data['reverted'])
        self.assertIn('ModuleNotFoundError', '\n'.join(data['without_change']['tail']))

    def test_restore_symlink_preserves_caller_file(self):
        self.write('caller/value.txt', 'Keep this file.\n')
        (self.repo / 'src').symlink_to(self.repo / 'caller', target_is_directory=True)
        self.commit()
        self.base = self.git('rev-parse', 'HEAD')
        (self.repo / 'src').unlink()
        self.write('src/value.txt', 'Temporary file.\n')
        self.change()
        data = self.check(0)
        self.assertEqual(data['verdict'], 'pass')
        self.assertEqual((self.repo / 'caller/value.txt').read_text(), 'Keep this file.\n')

    def test_tracked_fixture_is_reset_between_runs(self):
        self.write('tests/fixture.txt', 'ready\n')
        self.commit()
        self.base = self.git('rev-parse', 'HEAD')
        self.change('self.assertGreater(source.VALUE, 0)')
        command = [sys.executable, '-c',
                   "from pathlib import Path; "
                   "fixture = Path('tests/fixture.txt'); "
                   "assert fixture.read_text() == 'ready\\n'; "
                   "fixture.write_text('changed\\n')"]
        data = self.check(1, command=command)
        self.assertEqual(data['with_change']['exit'], 0)
        self.assertEqual(data['without_change']['exit'], 0)
        self.assertIn('tests pass without the change', data['reasons'])

    def test_source_file_replaced_by_test_directory(self):
        self.write('src', 'original source\n')
        self.commit()
        self.base = self.git('rev-parse', 'HEAD')
        (self.repo / 'src').unlink()
        self.write('src/test_value.py',
                   'import unittest\n'
                   'class ValueTest(unittest.TestCase):\n'
                   '    def test_value(self):\n        self.assertTrue(True)\n')
        self.commit()
        data = self.check(
            1, extra=['--test-path', 'src/test_value.py'],
            command=[sys.executable, '-m', 'unittest', 'discover', '-s', 'src'])
        self.assertEqual(data['verdict'], 'fail')
        self.assertIn('source path src overlaps test path src/test_value.py', data['reasons'])
        self.assertEqual(data['with_change'], {'exit': None, 'tail': []})
        self.assertEqual(data['without_change'], {'exit': None, 'tail': []})

    def test_directory_replacement_keeps_deleted_test_absent(self):
        self.write('always_test.py',
                   'import unittest\n'
                   'class AlwaysTest(unittest.TestCase):\n'
                   '    def test_pass(self):\n        self.assertTrue(True)\n')
        self.write('src/__init__.py', '')
        self.write('src/old_test.py', 'raise AssertionError\n')
        self.commit()
        self.base = self.git('rev-parse', 'HEAD')
        (self.repo / 'src/old_test.py').unlink()
        (self.repo / 'src/__init__.py').unlink()
        (self.repo / 'src').rmdir()
        for replacement in ('file', 'symlink'):
            with self.subTest(replacement=replacement):
                if replacement == 'file':
                    self.write('src', 'replacement\n')
                else:
                    (self.repo / 'src').unlink()
                    (self.repo / 'src').symlink_to('tests', target_is_directory=True)
                self.git('add', 'src')
                self.git('commit', '-qm', 'test: replace source directory')
                data = self.check(
                    1, extra=['--test-path', 'src/old_test.py'],
                    command=[sys.executable, '-m', 'unittest', 'discover',
                             '-p', '*test.py'])
                self.assertEqual(data['test_files'], ['src/old_test.py'])
                self.assertEqual(data['verdict'], 'fail')
                self.assertEqual(data['with_change'], {'exit': None, 'tail': []})
                self.assertEqual(data['without_change'], {'exit': None, 'tail': []})
                self.assertIn('source path src overlaps test path src/old_test.py',
                              data['reasons'])

    def test_no_changed_tests(self):
        self.write('source.py', 'VALUE = 2\n')
        self.commit()
        data = self.check(2)
        self.assertIn('no changed test files', data['reasons'])

    def test_no_changed_sources(self):
        self.write('tests/test_value.py', 'import unittest\n# Changed test file.\n')
        self.commit()
        data = self.check(2)
        self.assertIn('no changed source files', data['reasons'])

    def test_unknown_ref(self):
        self.change()
        data = self.check(2, extra=['--base', 'unknown-ref'])
        self.assertTrue(data['reasons'])

    def test_timeout_removes_worktree(self):
        self.change()
        data = self.check(1, extra=['--timeout', '0.1'],
                          command=[sys.executable, '-c', 'import time; time.sleep(60)'])
        self.assertIn('timeout', data['reasons'])
        self.assertIsNone(data['with_change']['exit'])
        self.assertIsNone(data['without_change']['exit'])


if __name__ == '__main__':
    unittest.main()

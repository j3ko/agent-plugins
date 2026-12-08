#!/usr/bin/env python3
"""Check that changed tests pass with a change and fail without its source files.

Run the supplied command in a temporary detached worktree. Keep the changed
tests at head, then restore the source files to the merge base for the second
run. Reject source and test paths if either is a proper ancestor of the other
in the merge-base tree or the head tree. Apply this overlap rule before either
run. Remove the temporary worktree after both runs, also on error or timeout.
A second-run failure can come from an import or collection error instead of an
assertion. The reviewer must read without_change.tail to confirm that the
failure checks the new behavior.
A command that starts processes in a new session must stop them itself.

Exit status: 0 = the verdict is pass, 1 = the verdict is fail,
2 = the arguments are not valid.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import signal
import subprocess
import sys
import tempfile


class UsageError(Exception):
    """The arguments are not valid."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise UsageError(message)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(['git', '-C', str(repo), *args],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode:
        raise UsageError(result.stderr.strip() or 'Git command failed')
    return result.stdout if '-z' in args else result.stdout.strip()


def run(command: list[str], root: Path, timeout: float | None) -> dict:
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(command, cwd=root, stdout=output,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            status = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            status = None
        output.seek(0)
        tail = output.read().decode('utf-8', errors='replace').splitlines()[-20:]
    return {'exit': status, 'tail': tail}


def main(argv: list[str] | None = None) -> int:
    summary = {'verdict': 'fail', 'reasons': [], 'head': None, 'merge_base': None,
               'command': [], 'test_paths': [], 'test_files': [], 'reverted': [],
               'with_change': {'exit': None, 'tail': []},
               'without_change': {'exit': None, 'tail': []}}
    status = 2
    try:
        parser = Parser(description=__doc__)
        parser.add_argument('--repo', required=True, type=Path)
        parser.add_argument('--base', required=True)
        parser.add_argument('--head', required=True)
        parser.add_argument('--test-path', action='append', required=True)
        parser.add_argument('--timeout', type=float)
        parser.add_argument('command', nargs=argparse.REMAINDER)
        args = parser.parse_args(argv)
        command = args.command
        if command[:1] == ['--']:
            command = command[1:]
        if not command:
            raise UsageError('no command')
        if args.timeout is not None and (not math.isfinite(args.timeout) or args.timeout <= 0):
            raise UsageError('timeout must be a positive number')
        paths = []
        for value in args.test_path:
            path = PurePosixPath(value)
            if path.is_absolute() or '..' in path.parts:
                raise UsageError('test paths must be repository-relative paths')
            paths.append(str(path))
        summary.update(command=command, test_paths=paths)
        repo = args.repo.resolve()
        git(repo, 'rev-parse', '--show-toplevel')
        head = git(repo, 'rev-parse', '--verify', '--end-of-options', args.head + '^{commit}')
        summary['head'] = head
        base = git(repo, 'rev-parse', '--verify', '--end-of-options', args.base + '^{commit}')
        merge_base = git(repo, 'merge-base', base, head)
        summary.update(head=head, merge_base=merge_base)
        changed = git(repo, 'diff', '--name-only', '--no-renames', '-z', merge_base, head)
        files = changed.rstrip('\0').split('\0') if changed else []
        def is_test(name: str) -> bool:
            return any(path == '.' or name == path or name.startswith(path + '/')
                       for path in paths)

        tests = [name for name in files if is_test(name)]
        sources = [name for name in files if name not in tests]
        summary['test_files'] = tests
        if not tests:
            raise UsageError('no changed test files')
        if not sources:
            raise UsageError('no changed source files')
        status = 1
        tree_paths = set()
        for revision in (merge_base, head):
            entries = git(repo, 'ls-tree', '-r', '--name-only', '-z', revision)
            for name in entries.rstrip('\0').split('\0') if entries else []:
                tree_paths.add(name)
                tree_paths.update(str(parent) for parent in PurePosixPath(name).parents
                                  if str(parent) != '.')
        tree_tests = sorted(name for name in tree_paths if is_test(name))
        for source in sources:
            for test in tree_tests:
                if source.startswith(test + '/') or test.startswith(source + '/'):
                    raise UsageError(f'source path {source} overlaps test path {test}')
        with tempfile.TemporaryDirectory(prefix='fail-without-change-') as temporary:
            worktree = Path(temporary) / 'worktree'
            try:
                git(repo, 'worktree', 'add', '--detach', str(worktree), head)
                summary['with_change'] = run(command, worktree, args.timeout)
                git(worktree, 'reset', '--hard', head)
                git(worktree, 'clean', '-fdx')
                added = []
                restored = set()
                for name in sources:
                    entries = git(repo, 'ls-tree', '-r', '-z', '--name-only', merge_base,
                                  '--', ':(literal)' + name)
                    names = entries.rstrip('\0').split('\0') if entries else []
                    restored.update(entry for entry in names if not is_test(entry))
                    if name not in names:
                        added.append(name)
                for name in sorted(added, key=lambda name: len(PurePosixPath(name).parts),
                                   reverse=True):
                    target = worktree / name
                    for parent in target.parents:
                        if parent == worktree:
                            break
                        if (parent.is_symlink() or
                                not Path(os.path.realpath(parent)).is_relative_to(worktree)):
                            raise UsageError('cannot delete through an unsafe parent: ' + name)
                    if target.is_symlink():
                        target.unlink()
                    elif target.is_dir():
                        shutil.rmtree(target)
                    elif target.exists():
                        target.unlink()
                for name in sorted(restored):
                    git(worktree, 'restore', '--source', merge_base, '--staged', '--worktree',
                        '--', ':(literal)' + name)
                summary['reverted'].extend(sources)
                summary['without_change'] = run(command, worktree, args.timeout)
            finally:
                try:
                    if worktree.exists():
                        git(repo, 'worktree', 'remove', '--force', str(worktree))
                finally:
                    git(repo, 'worktree', 'prune')
        before = summary['with_change']['exit']
        after = summary['without_change']['exit']
        if before is None or after is None:
            summary['reasons'].append('timeout')
        if before is not None and before != 0:
            summary['reasons'].append('tests fail with the change')
        if after == 0:
            summary['reasons'].append('tests pass without the change')
        if not summary['reasons']:
            summary['verdict'] = 'pass'
            status = 0
    except (UsageError, OSError) as error:
        summary['reasons'].append(str(error))
    print(json.dumps(summary))
    return status


if __name__ == '__main__':
    sys.exit(main())

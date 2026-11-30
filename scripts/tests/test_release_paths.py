import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'release-paths.py'


class PushRangeTests(unittest.TestCase):
    def test_multicommit_push_and_promotion_only_push(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, text=True).strip()

            def commit(path, content):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content)
                git('add', path)
                git('commit', '-qm', 'test change')
                return git('rev-parse', 'HEAD')

            def check(before, after, expected, metadata_after=None):
                metadata = root / 'context.json'
                metadata.write_text(json.dumps({'before': before, 'after': metadata_after or after}))
                result = subprocess.run([sys.executable, str(SCRIPT), str(metadata)], cwd=root,
                                        env={**os.environ, 'SOURCE_SHA': after}, text=True,
                                        capture_output=True)
                if expected is None:
                    self.assertNotEqual(result.returncode, 0)
                else:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), 'publish=' + expected)

            git('init', '-q')
            git('config', 'user.name', 'Test')
            git('config', 'user.email', 'test@example.com')
            base = commit('README.md', 'initial')
            commit('app/main.py', 'changed app')
            head = commit('README.md', 'docs after app change')
            check(base, head, 'true')
            check('0' * 40, head, 'true')
            promotion = commit('gitops/platform/release.json', '{}')
            check(head, promotion, 'false')
            check(head, promotion, None, metadata_after='a' * 40)

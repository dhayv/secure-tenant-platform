import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'promote-release.py'
SOURCE = 'a' * 40
DIGEST = 'sha256:' + 'b' * 64
MODEL = 'sha256:' + 'd' * 64


class PromotionTests(unittest.TestCase):
    def execute(self, main=SOURCE, existing=False, digest=DIGEST, model=MODEL):
        calls = []

        def command(args, **kwargs):
            calls.append(args)
            if args[:2] == ('gh', 'api'):
                return main
            if args[:3] == ('gh', 'pr', 'list'):
                return '[{"url":"existing-pr"}]' if existing else '[]'
            return ''

        with tempfile.TemporaryDirectory() as directory:
            previous = Path.cwd()
            try:
                os.chdir(directory)
                Path('gitops/platform').mkdir(parents=True)
                env = dict(GITHUB_REPOSITORY='example/repo', SOURCE_SHA=SOURCE,
                           IMAGE_DIGEST=digest, IMAGE_REPOSITORY='example/app',
                           MODEL_DIGEST=model,
                           RUNNER_TEMP=directory)
                with patch.dict(os.environ, env), patch('subprocess.check_output', command):
                    try:
                        runpy.run_path(str(SCRIPT), run_name='__main__')
                    except (SystemExit, AssertionError) as exc:
                        return calls, None, exc
                return calls, json.loads(Path('gitops/platform/release.json').read_text()), None
            finally:
                os.chdir(previous)

    def test_stale_release_cannot_mutate_git(self):
        calls, record, error = self.execute(main='c' * 40)
        self.assertIsInstance(error, SystemExit)
        self.assertFalse(any(call[0] == 'git' for call in calls))

    def test_malformed_digest_never_reaches_github(self):
        calls, record, error = self.execute(digest='latest')
        self.assertIsInstance(error, AssertionError)
        self.assertEqual(calls, [])

    def test_malformed_model_digest_never_reaches_github(self):
        calls, record, error = self.execute(model='model-latest')
        self.assertIsInstance(error, AssertionError)
        self.assertEqual(calls, [])

    def test_existing_promotion_is_not_overwritten(self):
        calls, record, error = self.execute(existing=True)
        self.assertIsInstance(error, SystemExit)
        self.assertFalse(any(call[0] == 'git' for call in calls))

    def test_record_matches_built_artifact_and_dispatches_checks(self):
        calls, record, error = self.execute()
        self.assertIsNone(error)
        self.assertEqual(record, dict(sourceCommit=SOURCE, imageDigest=DIGEST,
                                     imageRepository='example/app', modelDigest=MODEL))
        self.assertEqual(calls[-1], ('gh', 'workflow', 'run', 'ci.yml', '--repo',
                                    'example/repo', '--ref', 'promote/' + SOURCE))
        self.assertFalse(any(call[:3] == ('gh', 'pr', 'merge') for call in calls))


if __name__ == '__main__':
    unittest.main()

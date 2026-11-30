"""Open a reviewed GitOps promotion; never merge or deploy directly."""
import json
import os
import re
import subprocess
from pathlib import Path


def run(*args):
    return subprocess.check_output(args, text=True).strip()


repo = os.environ['GITHUB_REPOSITORY']
source = os.environ['SOURCE_SHA']
digest = os.environ['IMAGE_DIGEST']
image = os.environ['IMAGE_REPOSITORY']
model = os.environ['MODEL_DIGEST']
assert re.fullmatch(r'[0-9a-f]{40}', source), 'Invalid source commit'
assert re.fullmatch(r'sha256:[0-9a-f]{64}', digest), 'Invalid image digest'
assert re.fullmatch(r'[a-zA-Z0-9./_-]+', image), 'Invalid image repository'
assert re.fullmatch(r'sha256:[0-9a-f]{64}', model), 'Invalid model digest'
# A delayed run must not propose an older release over a newer main commit.
main = run('gh', 'api', f'repos/{repo}/git/ref/heads/main', '--jq', '.object.sha')
if main != source:
    raise SystemExit('Main advanced; release is not promoted. Run CI on current main.')
branch = f'promote/{source}'
existing = json.loads(run('gh', 'pr', 'list', '--repo', repo, '--head', branch,
                          '--state', 'all', '--json', 'url'))
if existing:
    print('Promotion already exists:', existing[0]['url'])
    raise SystemExit(0)
run('git', 'switch', '-c', branch)
Path('gitops/platform/release.json').write_text(json.dumps({
    'sourceCommit': source,
    'imageRepository': image,
    'imageDigest': digest,
    'modelDigest': model,
}, indent=2) + '\n')
run('git', 'config', 'user.name', 'github-actions[bot]')
run('git', 'config', 'user.email', '41898282+github-actions[bot]@users.noreply.github.com')
run('git', 'add', 'gitops/platform/release.json')
run('git', 'commit', '-m', f'Promote image {source[:12]}')
run('git', 'push', 'origin', f'HEAD:refs/heads/{branch}')
body = Path(os.environ.get('RUNNER_TEMP', '/tmp')) / 'promotion-body.md'
body.write_text(f'''Deploy `{image}@{digest}` built from `{source}`.

Model artifact: `{image}@{model}` (trained from gated data, evaluated, signed, with an ML-BOM).

The release workflow completed scanning, signing, SBOM generation, and provenance.
Merging updates Argo CD's desired state. Check the tenant Applications and PostSync
verification jobs after synchronization. Revert this promotion to restore the
previous release record; do not use Helm rollback against Argo-managed workloads.
''')
print(run('gh', 'pr', 'create', '--repo', repo, '--base', 'main', '--head', branch,
          '--title', f'Promote image {source[:12]}', '--body-file', str(body)))
# GITHUB_TOKEN-created PRs do not trigger pull_request workflows. Dispatch CI
# explicitly against the promotion branch so the exact proposed commit is tested.
run('gh', 'workflow', 'run', 'ci.yml', '--repo', repo, '--ref', branch)

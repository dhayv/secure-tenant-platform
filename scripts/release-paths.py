"""Validate CI metadata and select releases using the entire push range."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

context = json.loads(Path(sys.argv[1]).read_text())
before, after = context['before'], context['after']
for sha in (before, after):
    if not isinstance(sha, str) or not re.fullmatch('[0-9a-f]{40}', sha):
        raise SystemExit('Invalid push SHA')
if after != os.environ['SOURCE_SHA']:
    raise SystemExit('CI artifact does not match the triggering commit')
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
if head != after:
    raise SystemExit('Checkout does not match the tested commit')
if before == '0' * 40:
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', after], text=True)
else:
    # Fail closed for a force push or missing history rather than guessing a base.
    subprocess.run(['git', 'merge-base', '--is-ancestor', before, after], check=True)
    paths = subprocess.check_output(['git', 'diff', '--name-only', before, after], text=True)
selected = any(path.startswith(('app/', 'helm/fastapi/', 'model/')) or path in (
    'scripts/promote-release.py', 'scripts/release-paths.py', 'scripts/bundle-model.py', '.github/workflows/release.yml'
) for path in paths.splitlines())
print('publish=' + str(selected).lower())

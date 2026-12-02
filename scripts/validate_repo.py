#!/usr/bin/env python3
"""Offline validation. Intentionally conservative; use a real secret scanner too."""
from pathlib import Path
import compileall
import json
import re
import sys

root = Path(__file__).resolve().parents[1]
required = [
    'aws/lambda_function.py',
    'stages/stage3/nexus_core.py',
    'stages/stage4/nexus_worker.py',
    'stages/stage4/nexus_queue.py',
    'stages/stage5/nexus_edge.py',
    'stages/v1.2/nexus_homelab.py',
    'alexa/interaction-model/en-GB.example.json',
    'docs/SETUP.md',
]
for path in required:
    assert (root/path).is_file(), f'Missing: {path}'
for file in root.rglob('*.py'):
    if '.git' in file.parts: continue
    assert compileall.compile_file(str(file), quiet=1), f'Python syntax: {file}'
for file in root.rglob('*.json'):
    if '.git' in file.parts: continue
    json.loads(file.read_text())
model=json.loads((root/'alexa/interaction-model/en-GB.example.json').read_text())
names={v['name'] for v in model['interactionModel']['languageModel']['intents']}
assert {'ChatIntent','StartHealthJobIntent','CheckJobIntent','StartHomelabJobIntent'} <= names
repo_files=[p for p in root.rglob('*') if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts]
for p in repo_files:
    assert not p.name.endswith(('.sqlite3','.pem','.key','.gpg'))
    if p.name == 'validate_repo.py': continue  # avoid matching the detector's own patterns
    if p.suffix not in ('.py','.md','.json','.sh','.yml','.yaml','.example','.service','.txt'): continue
    value=p.read_text(errors='replace')
    for pat in (r'(?<!\d)192\.168\.0\.\d{1,3}(?!\d)',r'747071800756',r'NEXUS_EDGE_TOKEN=[A-Za-z0-9_-]{48,}'):
        assert not re.search(pat,value), f'Possible private value in {p}'
print('NEXUS_REPO_VALIDATION_OK')

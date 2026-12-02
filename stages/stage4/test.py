#!/usr/bin/env python3
"""Integration tests against locally running Stage 3 + Stage 4 services."""
import json
import os
import socket
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOST = 'http://127.0.0.1:8771'


def fail(message):
    raise SystemExit('TEST_FAILED: ' + message)


def fetch(path, method='GET', obj=None, token=None):
    data = json.dumps(obj).encode() if obj is not None else None
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(HOST + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


if __name__ == '__main__':
    env_file = Path.home() / '.config' / 'nexus' / 'core.env'
    if not env_file.exists():
        fail('Missing Stage 3 configuration file')
    # Read only NEXUS_API_KEY to avoid sourcing any arbitrary shell in tests.
    token = None
    for line in env_file.read_text().splitlines():
        if line.startswith('NEXUS_API_KEY='):
            token = line.partition('=')[2].strip().strip('"\'')
    if not token or len(token) < 32:
        fail('NEXUS_API_KEY missing or invalid')

    print('=== 1. HEALTH ===')
    for attempt in range(40):
        try:
            code, res = fetch('/health')
            if code == 200 and res.get('status') == 'ok':
                break
        except (urllib.error.URLError, OSError, TimeoutError):
            pass
        time.sleep(0.25)
    else:
        fail('Queue did not become healthy after restart')
    print('PASS: Queue healthy')

    print('=== 2. AUTHENTICATION ===')
    code, _ = fetch('/v1/jobs', 'POST', {'tool': 'nexus.ping', 'args': {}})
    assert code == 401, code
    code, _ = fetch('/v1/jobs/' + '0' * 32)
    assert code == 401, code
    print('PASS: Submitting and retrieving require authentication')

    print('=== 3. RESTRICTED TOOLS ===')
    code, _ = fetch('/v1/jobs', 'POST', {'tool': 'system.exec', 'args': {'command': 'whoami'}}, token)
    assert code == 403, code
    code, _ = fetch('/v1/jobs', 'POST', {'tool': 'nexus.service_status', 'args': {'service': 'sshd.service'}}, token)
    assert code == 400, code
    print('PASS: Unknown tools and unapproved services blocked')

    print('=== 4. SUBMIT & COMPLETE ===')
    code, res = fetch('/v1/jobs', 'POST', {'tool': 'nexus.health_summary', 'args': {}}, token)
    assert code == 202, (code, res)
    job_id = res.get('job_id')
    assert isinstance(job_id, str) and len(job_id) == 32
    print('Accepted job:', job_id)
    job = None
    for _ in range(30):
        code, res = fetch('/v1/jobs/' + job_id, token=token)
        assert code == 200, (code, res)
        job = res['job']
        if job['state'] in ('completed', 'failed'):
            break
        time.sleep(.5)
    assert job['state'] == 'completed', job
    assert isinstance(job.get('result', {}).get('services'), list), job
    print('PASS: Job completed through restricted Stage 3 Nexus Core')

    print('=== 5. SQLITE PERSISTENCE ===')
    db = Path.home() / '.local' / 'state' / 'nexus' / 'jobs.sqlite3'
    assert db.exists(), db
    con = sqlite3.connect(db)
    try:
        saved = con.execute('SELECT state FROM jobs WHERE id=?', (job_id,)).fetchone()
        assert saved and saved[0] == 'completed', saved
    finally:
        con.close()
    print('PASS: Job stored persistently in SQLite')

    print('=== 6. LOCAL LISTENER ===')
    with open('/proc/net/tcp') as fh:
        lines = fh.readlines()
    # Port 8771 = 0x2243; 0100007F is 127.0.0.1 in /proc/net/tcp.
    matches = [line.strip().split()[1] for line in lines[1:] if line.strip().split()[1].endswith(':2243')]
    assert matches and all(m == '0100007F:2243' for m in matches), matches
    print('PASS: Queue listens on IPv4 localhost only')

    print('=== 7. ORIGINAL SERVICES ===')
    import subprocess
    for service in ('hermes-gateway.service', 'hermes-alexa.service', 'nexus-core.service',
                    'nexus-queue.service', 'nexus-worker.service'):
        result = subprocess.run(['systemctl', '--user', 'is-active', service], capture_output=True, text=True)
        assert result.returncode == 0 and result.stdout.strip() == 'active', (service, result.stdout)
    print('PASS: All five services active')
    print('STAGE4_OK')

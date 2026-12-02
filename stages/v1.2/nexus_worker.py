#!/usr/bin/env python3
"""Single worker that executes only Stage 3 allowlisted tools (never shells)."""
import json
import logging
import os
import time
import urllib.error
import urllib.request
from queue_common import claim_next, finish, init_db, purge_finished, validate_tool

CORE_URL = 'http://127.0.0.1:8770/v1/tools/call'
TOKEN = os.environ.get('NEXUS_API_KEY', '')
LOG = logging.getLogger('nexus-worker')


def invoke(tool, args):
    validate_tool(tool, args)
    body = json.dumps({'tool': tool, 'args': args}, separators=(',', ':')).encode('utf-8')
    req = urllib.request.Request(CORE_URL, data=body, method='POST', headers={
        'Authorization': 'Bearer ' + TOKEN,
        'Content-Type': 'application/json',
        'User-Agent': 'NexusJobWorker/1.1',
    })
    try:
        with urllib.request.urlopen(req, timeout=40 if tool.startswith('homelab.') else 12) as res:
            payload = json.load(res)
    except urllib.error.HTTPError as e:
        raise RuntimeError('core_http_' + str(e.code)) from None
    except (TimeoutError, OSError, urllib.error.URLError) as e:
        raise RuntimeError('core_unavailable') from None
    if not isinstance(payload, dict) or payload.get('ok') is not True or 'result' not in payload:
        raise RuntimeError('invalid_core_response')
    return payload['result']


def main():
    if len(TOKEN) < 32:
        raise SystemExit('NEXUS_API_KEY missing or invalid')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    con = init_db()
    last_purge = 0
    try:
        while True:
            now = time.monotonic()
            if now - last_purge > 60:
                purge_finished(con)
                last_purge = now
            job = claim_next(con)
            if job is None:
                time.sleep(0.5)
                continue
            try:
                args = json.loads(job['args_json'])
                result = invoke(job['tool'], args)
                finish(con, job['id'], result=result)
                LOG.info('Completed job id=%s tool=%s', job['id'], job['tool'])
            except Exception as exc:
                # Log only a stable error type/message: never log job arguments or auth tokens.
                message = str(exc)[:120] if isinstance(exc, RuntimeError) else 'execution_failed'
                finish(con, job['id'], error=message)
                LOG.warning('Failed job id=%s tool=%s error=%s', job['id'], job['tool'], message)
    finally:
        con.close()


if __name__ == '__main__':
    main()

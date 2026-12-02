"""Shared persistence, validation, and auth helpers for Nexus Stage 4.

No external Python dependencies. Stage 3 tools are the sole execution backend.
"""
import hmac
import json
import os
import sqlite3
import time
import uuid
from nexus_homelab import allowed_hosts
from pathlib import Path

STATE_DIR = Path.home() / '.local' / 'state' / 'nexus'
DB_PATH = STATE_DIR / 'jobs.sqlite3'
ALLOWED = {
    'nexus.ping',
    'nexus.health_summary',
    'nexus.service_status',
    'homelab.summary',
    'homelab.host_status',
    'homelab.query',
}
ALLOWED_SERVICES = {'hermes-gateway.service', 'hermes-alexa.service'}
MAX_PENDING = 100
RESULT_TTL = 7 * 86400


def validate_tool(tool, args):
    if not isinstance(tool, str) or tool not in ALLOWED:
        raise PermissionError('tool_not_permitted')
    if not isinstance(args, dict):
        raise ValueError('args_must_be_object')
    if tool in ('nexus.ping', 'nexus.health_summary', 'homelab.summary'):
        if args:
            raise ValueError('this_tool_takes_no_arguments')
    elif tool == 'nexus.service_status':
        if set(args) != {'service'} or args.get('service') not in ALLOWED_SERVICES:
            raise ValueError('service_not_allowlisted')
    elif tool == 'homelab.host_status':
        if set(args) != {'host'} or not isinstance(args.get('host'), str) or args['host'] not in allowed_hosts():
            raise ValueError('host_not_allowlisted')
    elif tool == 'homelab.query':
        if set(args) not in ({'query'}, {'query', 'context'}):
            raise ValueError('invalid_natural_query_args')
        if not isinstance(args.get('query'), str) or not 1 <= len(args['query'].strip()) <= 250:
            raise ValueError('invalid_natural_query')
        if 'context' in args and (not isinstance(args['context'], str) or not 1 <= len(args['context'].strip()) <= 250):
            raise ValueError('invalid_natural_query_context')
    return tool, args


def init_db():
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(STATE_DIR, 0o700)
    con = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    con.execute('PRAGMA busy_timeout=10000')
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA synchronous=FULL')
    con.execute('''CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        tool TEXT NOT NULL,
        args_json TEXT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('queued','running','completed','failed')),
        created_at INTEGER NOT NULL,
        started_at INTEGER,
        finished_at INTEGER,
        lease_until INTEGER,
        attempts INTEGER NOT NULL DEFAULT 0,
        result_json TEXT,
        error TEXT
    )''')
    con.execute('CREATE INDEX IF NOT EXISTS idx_jobs_state_created ON jobs(state, created_at)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_jobs_finished ON jobs(finished_at)')
    # SQLite may create WAL and SHM files as necessary; umask 077 is set by the services.
    if DB_PATH.exists():
        os.chmod(DB_PATH, 0o600)
    return con


def authorised(header, token):
    return bool(token) and hmac.compare_digest(header or '', 'Bearer ' + token)


def enqueue(con, tool, args):
    now = int(time.time())
    job_id = uuid.uuid4().hex
    con.execute('BEGIN IMMEDIATE')
    try:
        count = con.execute("SELECT COUNT(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]
        if count >= MAX_PENDING:
            con.execute('ROLLBACK')
            return None
        con.execute('INSERT INTO jobs (id,tool,args_json,state,created_at) VALUES (?,?,?,?,?)',
                    (job_id, tool, json.dumps(args, separators=(',', ':')), 'queued', now))
        con.execute('COMMIT')
    except Exception:
        con.execute('ROLLBACK')
        raise
    return job_id


def get_job(con, job_id):
    con.row_factory = sqlite3.Row
    row = con.execute('SELECT id,tool,state,created_at,started_at,finished_at,attempts,result_json,error FROM jobs WHERE id=?',
                      (job_id,)).fetchone()
    if row is None:
        return None
    result = {k: row[k] for k in ('id','tool','state','created_at','started_at','finished_at','attempts')}
    if row['state'] == 'completed':
        result['result'] = json.loads(row['result_json']) if row['result_json'] else None
    if row['state'] == 'failed':
        result['error'] = row['error'] or 'execution_failed'
    return result


def claim_next(con):
    now = int(time.time())
    con.execute('BEGIN IMMEDIATE')
    try:
        # A worker that crashed while holding a job cannot block it forever.
        con.execute("UPDATE jobs SET state='queued', lease_until=NULL "
                    "WHERE state='running' AND lease_until < ? AND attempts < 3", (now,))
        con.execute("UPDATE jobs SET state='failed', finished_at=?, error='retry_limit_exceeded' "
                    "WHERE state='running' AND lease_until < ? AND attempts >= 3", (now, now))
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT id,tool,args_json,attempts FROM jobs WHERE state='queued' "
                          "ORDER BY created_at,id LIMIT 1").fetchone()
        if row:
            con.execute("UPDATE jobs SET state='running', started_at=?, lease_until=?, attempts=attempts+1 "
                        "WHERE id=?", (now, now + 45, row['id']))
        con.execute('COMMIT')
        return dict(row) if row else None
    except Exception:
        con.execute('ROLLBACK')
        raise


def finish(con, job_id, result=None, error=None):
    now = int(time.time())
    con.execute("UPDATE jobs SET state=?, finished_at=?, lease_until=NULL, result_json=?, error=? WHERE id=? "
                "AND state='running'", ('failed' if error else 'completed', now,
                                        None if error else json.dumps(result, separators=(',', ':')),
                                        error, job_id))


def purge_finished(con):
    expiry = int(time.time()) - RESULT_TTL
    con.execute("DELETE FROM jobs WHERE state IN ('completed','failed') AND finished_at < ?", (expiry,))

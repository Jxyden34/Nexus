#!/usr/bin/env python3
"""Authenticated localhost API to submit and retrieve persistent, allowlisted jobs."""
import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from queue_common import authorised, enqueue, get_job, init_db, validate_tool

HOST = '127.0.0.1'
PORT = int(os.environ.get('NEXUS_QUEUE_PORT', '8771'))
TOKEN = os.environ.get('NEXUS_API_KEY', '')
LOG = logging.getLogger('nexus-queue')
ID = re.compile(r'/v1/jobs/([0-9a-f]{32})\Z')


class Handler(BaseHTTPRequestHandler):
    server_version = 'NexusQueue/1.1'
    sys_version = ''

    def log_message(self, format, *args):
        # Do not include auth header or payloads in logs.
        LOG.info('%s %s', self.client_address[0], format % args)

    def reply(self, code, data):
        blob = json.dumps(data, separators=(',', ':')).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def ok_auth(self):
        if not authorised(self.headers.get('Authorization'), TOKEN):
            self.reply(401, {'error': 'unauthorised'})
            return False
        return True

    def do_GET(self):
        if self.path == '/health':
            self.reply(200, {'status': 'ok', 'component': 'nexus-queue', 'version': '1.1-stage4'})
            return
        match = ID.fullmatch(self.path)
        if not match:
            self.reply(404, {'error': 'not_found'})
            return
        if not self.ok_auth():
            return
        try:
            con = init_db()
            try:
                job = get_job(con, match.group(1))
            finally:
                con.close()
            self.reply(200, {'ok': True, 'job': job}) if job else self.reply(404, {'error': 'not_found'})
        except Exception:
            LOG.exception('Job lookup failed')
            self.reply(500, {'error': 'internal_error'})

    def do_POST(self):
        if self.path != '/v1/jobs':
            self.reply(404, {'error': 'not_found'})
            return
        if not self.ok_auth():
            return
        try:
            size = int(self.headers.get('Content-Length', '-1'))
            if not 1 <= size <= 4096:
                self.reply(413, {'error': 'invalid_body_size'})
                return
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or set(body) != {'tool','args'}:
                raise ValueError('invalid_fields')
            tool, args = validate_tool(body['tool'], body['args'])
            con = init_db()
            try:
                job_id = enqueue(con, tool, args)
            finally:
                con.close()
            if not job_id:
                self.reply(429, {'error': 'queue_full'})
                return
            self.reply(202, {'ok': True, 'job_id': job_id, 'state': 'queued'})
        except PermissionError:
            self.reply(403, {'error': 'tool_not_permitted'})
        except (ValueError, TypeError):
            self.reply(400, {'error': 'bad_request'})
        except Exception:
            LOG.exception('Job submission failed')
            self.reply(500, {'error': 'internal_error'})


def main():
    if len(TOKEN) < 32:
        raise SystemExit('NEXUS_API_KEY missing or invalid')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    con = init_db()
    con.close()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True
    LOG.info('Nexus Queue API listening on %s:%s', HOST, PORT)
    server.serve_forever(poll_interval=0.5)


if __name__ == '__main__':
    main()

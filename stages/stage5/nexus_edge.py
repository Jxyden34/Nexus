#!/usr/bin/env python3
"""Stage 5 local-only Nexus edge: preserve existing Alexa chat and expose allowlisted jobs.

Upstream 8765 remains the existing Alexa bridge. Upstream 8771 remains local Nexus Queue.
Access to job endpoints requires a DIFFERENT high-entropy edge token; the queue's
internal NEXUS_API_KEY is not exposed to clients. Keep behind Cloudflare Access.
"""
import hmac
import json
import logging
import os
import re
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get('NEXUS_EDGE_HOST', '127.0.0.1')
PORT = int(os.environ.get('NEXUS_EDGE_PORT', '8772'))
EDGE_TOKEN = os.environ.get('NEXUS_EDGE_TOKEN', '')
CORE_TOKEN = os.environ.get('NEXUS_API_KEY', '')
CHAT_UPSTREAM = os.environ.get('NEXUS_CHAT_UPSTREAM', 'http://127.0.0.1:8765')
JOBS_UPSTREAM = os.environ.get('NEXUS_JOBS_UPSTREAM', 'http://127.0.0.1:8771')
MAX_CHAT_BYTES = 1024 * 1024
MAX_JOB_BYTES = 4096
MAX_REPLY_BYTES = 1024 * 1024
JOB_ID_PATH = re.compile(r'/v1/jobs/[0-9a-f]{32}\Z')
LOG = logging.getLogger('nexus-edge')


class Handler(BaseHTTPRequestHandler):
    server_version = 'NexusEdge/1.1'
    sys_version = ''

    def log_message(self, fmt, *args):
        LOG.info('%s %s', self.client_address[0], fmt % args)

    def respond(self, code, data, kind='application/json'):
        if isinstance(data, dict):
            data = json.dumps(data, separators=(',', ':')).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def job_authorised(self):
        supplied = self.headers.get('Authorization', '')
        if not hmac.compare_digest(supplied, 'Bearer ' + EDGE_TOKEN):
            self.respond(401, {'error': 'unauthorised'})
            return False
        return True

    def request_body(self, maximum):
        try:
            size = int(self.headers.get('Content-Length', '-1'))
        except ValueError:
            size = -1
        if not 1 <= size <= maximum:
            self.respond(413, {'error': 'invalid_body_size'})
            return None
        return self.rfile.read(size)

    def upstream(self, url, method, body, headers, timeout):
        request = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = response.read(MAX_REPLY_BYTES + 1)
                if len(payload) > MAX_REPLY_BYTES:
                    return self.respond(502, {'error': 'upstream_response_too_large'})
                return self.respond(response.status, payload, response.headers.get('Content-Type', 'application/json'))
        except urllib.error.HTTPError as exc:
            # Keep error responses generic; never forward authentication diagnostics.
            code = exc.code if exc.code in (400, 401, 403, 404, 413, 429) else 502
            return self.respond(code, {'error': 'upstream_rejected'})
        except (urllib.error.URLError, TimeoutError, OSError):
            LOG.warning('An upstream request failed: method=%s', method)
            return self.respond(502, {'error': 'upstream_unavailable'})

    def do_GET(self):
        if self.path == '/health':
            return self.respond(200, {'status': 'ok', 'component': 'nexus-edge', 'version': '1.1-stage5'})
        if JOB_ID_PATH.fullmatch(self.path):
            if not self.job_authorised():
                return
            return self.upstream(
                JOBS_UPSTREAM + self.path, 'GET', None,
                {'Authorization': 'Bearer ' + CORE_TOKEN, 'User-Agent': 'NexusEdge/1.1'}, 4,
            )
        return self.respond(404, {'error': 'not_found'})

    def do_POST(self):
        if self.path == '/v1/jobs':
            if not self.job_authorised():
                return
            body = self.request_body(MAX_JOB_BYTES)
            if body is None:
                return
            # Extra pre-validation; the local queue is still authoritative.
            try:
                obj = json.loads(body)
                if not isinstance(obj, dict) or set(obj) != {'tool', 'args'}:
                    raise ValueError('Invalid job payload')
            except (ValueError, UnicodeError):
                return self.respond(400, {'error': 'bad_request'})
            return self.upstream(
                JOBS_UPSTREAM + '/v1/jobs', 'POST', body,
                {'Authorization': 'Bearer ' + CORE_TOKEN,
                 'Content-Type': 'application/json', 'User-Agent': 'NexusEdge/1.1'}, 4,
            )

        if self.path == '/v1/chat/completions':
            # Preserve the original Hermes bearer token. Never substitute CORE_TOKEN.
            auth = self.headers.get('Authorization', '')
            if not auth.startswith('Bearer ') or len(auth) < 16:
                return self.respond(401, {'error': 'unauthorised'})
            body = self.request_body(MAX_CHAT_BYTES)
            if body is None:
                return
            return self.upstream(
                CHAT_UPSTREAM + '/v1/chat/completions', 'POST', body,
                {'Authorization': auth, 'Content-Type': 'application/json',
                 'Accept': 'application/json', 'User-Agent': 'NexusEdge/1.1'}, 27,
            )
        return self.respond(404, {'error': 'not_found'})


def main():
    if len(EDGE_TOKEN) < 48 or len(CORE_TOKEN) < 32 or EDGE_TOKEN == CORE_TOKEN:
        raise SystemExit('Missing or weak independent Nexus edge or core API token')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    LOG.info('Nexus Edge listening on %s:%s', HOST, PORT)
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True
    server.serve_forever(poll_interval=0.5)


if __name__ == '__main__':
    main()

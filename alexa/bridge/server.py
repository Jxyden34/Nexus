#!/usr/bin/env python3
"""Reference Alexa -> Hermes forwarding bridge.

Reconstructed example, NOT a byte-for-byte export of the original running
PocketOracle service. Review/test before replacing any working bridge.

Run behind Cloudflare Access. This listens on LAN when BRIDGE_HOST=0.0.0.0;
firewall port 8765 to trusted Cloudflare Tunnel connector hosts only.
"""
import json
import logging
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get('BRIDGE_HOST', '127.0.0.1')
PORT = int(os.environ.get('BRIDGE_PORT', '8765'))
HERMES_URL = os.environ.get('HERMES_URL', 'http://127.0.0.1:8642/v1/chat/completions')
MAX_BODY = 1024 * 1024
LOG = logging.getLogger('hermes-alexa-bridge')


class Handler(BaseHTTPRequestHandler):
    server_version = 'NexusBridge/1.0'
    sys_version = ''

    def log_message(self, fmt, *args):
        LOG.info('%s %s', self.client_address[0], fmt % args)

    def reply(self, status, body, content_type='application/json'):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != '/health':
            return self.reply(404, b'{"error":"not_found"}')
        self.reply(200, json.dumps({'status': 'ok', 'service': 'nexus-bridge'}).encode())

    def do_POST(self):
        if self.path != '/v1/chat/completions':
            return self.reply(404, b'{"error":"not_found"}')
        auth = self.headers.get('Authorization', '')
        if not auth.startswith('Bearer ') or len(auth) <= len('Bearer '):
            return self.reply(401, b'{"error":"unauthorised"}')
        try:
            size = int(self.headers.get('Content-Length', '-1'))
        except ValueError:
            return self.reply(400, b'{"error":"invalid_content_length"}')
        if not 0 < size <= MAX_BODY:
            return self.reply(413, b'{"error":"invalid_body_size"}')
        body = self.rfile.read(size)
        try:
            payload = json.loads(body)
            if not isinstance(payload, dict) or not isinstance(payload.get('messages'), list):
                raise ValueError('Invalid messages')
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            return self.reply(400, b'{"error":"bad_request"}')
        request = urllib.request.Request(
            HERMES_URL,
            data=body,
            method='POST',
            headers={
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': auth,
                'User-Agent': 'NexusAlexaBridge/1.0',
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=27) as upstream:
                response = upstream.read(MAX_BODY + 1)
                if len(response) > MAX_BODY:
                    return self.reply(502, b'{"error":"upstream_response_too_large"}')
                self.reply(upstream.status, response, 'application/json')
        except urllib.error.HTTPError as exc:
            LOG.warning('Hermes returned HTTP %s', exc.code)
            self.reply(exc.code, b'{"error":"upstream_http_error"}')
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            LOG.warning('Hermes connection failure: %s', type(exc).__name__)
            self.reply(502, b'{"error":"upstream_unavailable"}')


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    LOG.info('Starting Nexus bridge on %s:%s', HOST, PORT)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Nexus v1.4: localhost-only, read-only tool router."""
import hmac
import json
import logging
import os
import subprocess
from nexus_homelab import run as homelab_run
from nexus_natural import answer as natural_answer
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = '127.0.0.1'
PORT = int(os.getenv('NEXUS_PORT', '8770'))
TOKEN = os.environ.get('NEXUS_API_KEY', '')
SERVICES = ('hermes-gateway.service', 'hermes-alexa.service')
LOG = logging.getLogger('nexus-core')


def service_status(service):
    if service not in SERVICES:
        raise ValueError('Service is not in the approved allowlist')
    try:
        proc = subprocess.run(
            ['systemctl', '--user', 'is-active', service],
            capture_output=True, text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {'service': service, 'status': 'unknown'}
    state = proc.stdout.strip() or 'unknown'
    if state not in ('active', 'inactive', 'failed', 'activating', 'deactivating', 'reloading'):
        state = 'unknown'
    return {'service': service, 'status': state}


def run_tool(tool, args):
    if not isinstance(args, dict):
        raise ValueError('args must be an object')
    if tool == 'nexus.ping':
        if args:
            raise ValueError('nexus.ping takes no arguments')
        return {'reply': 'pong', 'component': 'nexus-core', 'version': '1.4' }
    if tool == 'nexus.service_status':
        if set(args) != {'service'} or not isinstance(args['service'], str):
            raise ValueError('A single string service argument is required')
        return service_status(args['service'])
    if tool == 'nexus.health_summary':
        if args:
            raise ValueError('nexus.health_summary takes no arguments')
        return {'services': [service_status(s) for s in SERVICES]}
    if tool == 'homelab.summary':
        if args:
            raise ValueError('homelab.summary takes no arguments')
        return homelab_run()
    if tool == 'homelab.host_status':
        if set(args) != {'host'} or not isinstance(args.get('host'), str):
            raise ValueError('homelab.host_status needs a host')
        return homelab_run(args['host'])
    if tool == 'homelab.query':
        if set(args) not in ({'query'}, {'query', 'context'}):
            raise ValueError('A bounded question and optional context are required')
        return natural_answer(args['query'], args.get('context'))
    raise PermissionError('Tool is not enabled')


class Handler(BaseHTTPRequestHandler):
    server_version = 'NexusCore/1.4'
    sys_version = ''

    def log_message(self, fmt, *args):
        LOG.info('%s %s', self.client_address[0], fmt % args)

    def reply(self, code, payload):
        data = json.dumps(payload, separators=(',', ':')).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def authorised(self):
        header = self.headers.get('Authorization', '')
        expected = 'Bearer ' + TOKEN
        return bool(TOKEN) and hmac.compare_digest(header, expected)

    def do_GET(self):
        if self.path == '/health':
            self.reply(200, {'status': 'ok', 'component': 'nexus-core', 'version': '1.4' })
        else:
            self.reply(404, {'error': 'not_found'})

    def do_POST(self):
        if self.path != '/v1/tools/call':
            self.reply(404, {'error': 'not_found'})
            return
        if not self.authorised():
            self.reply(401, {'error': 'unauthorised'})
            return
        try:
            size = int(self.headers.get('Content-Length', '-1'))
            if size < 1 or size > 4096:
                self.reply(413, {'error': 'invalid_body_size'})
                return
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or set(data) != {'tool', 'args'}:
                raise ValueError('Expected tool and args')
            if not isinstance(data['tool'], str):
                raise ValueError('tool must be a string')
            result = run_tool(data['tool'], data['args'])
            self.reply(200, {'ok': True, 'result': result})
        except PermissionError:
            self.reply(403, {'error': 'tool_not_permitted'})
        except (ValueError, json.JSONDecodeError, TypeError):
            self.reply(400, {'error': 'bad_request'})
        except Exception:
            LOG.exception('Unexpected tool failure')
            self.reply(500, {'error': 'internal_error'})


def main():
    if len(TOKEN) < 32:
        raise SystemExit('NEXUS_API_KEY missing or too short')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    LOG.info('Nexus Core listening on %s:%s', HOST, PORT)
    server.serve_forever(poll_interval=0.5)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""On-device integration tests; print no credentials or private host diagnostics."""
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

CORE = 'http://127.0.0.1:8770/v1/tools/call'
QUEUE = 'http://127.0.0.1:8771'
conf = Path.home() / '.config/nexus/core.env'
token = next((line.partition('=')[2].strip() for line in conf.read_text().splitlines()
              if line.startswith('NEXUS_API_KEY=')), '')
assert len(token) >= 32, 'Missing Nexus Core token'

def fetch(url, method='GET', obj=None, with_token=True):
    body = json.dumps(obj).encode('utf-8') if obj is not None else None
    headers = {'Content-Type':'application/json'}
    if with_token:headers['Authorization']='Bearer '+token
    req=urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=40 if url.endswith('/v1/tools/call') else 5) as res:
            return res.status,json.load(res)
    except urllib.error.HTTPError as e:
        return e.code,json.loads(e.read().decode())

print('=== V1.2 CORE / QUEUE ===')
for port in (8770,8771):
    for attempt in range(40):
        try:
            code,data=fetch(f'http://127.0.0.1:{port}/health',with_token=False)
            if code==200 and data['status']=='ok':break
        except (urllib.error.URLError,OSError):pass
        time.sleep(.25)
    else:raise AssertionError(f'Port {port} not ready')
print('PASS: Core and queue healthy')

print('=== PERMISSIONS ===')
code,_=fetch(CORE,method='POST',obj={'tool':'homelab.summary','args':{}},with_token=False)
assert code==401,code
code,_=fetch(CORE,method='POST',obj={'tool':'homelab.reboot','args':{}})
assert code==403,code
code,_=fetch(QUEUE+'/v1/jobs',method='POST',obj={'tool':'homelab.host_status','args':{'host':'earth'}})
assert code in (400,403),code
print('PASS: Auth enforced, unknown commands and retired hosts blocked')

print('=== DIRECT LOCAL PROBE ===')
code,body=fetch(CORE,method='POST',obj={'tool':'homelab.host_status','args':{'host':'pocketoracle'}})
assert code==200 and body.get('ok'),(code,body)
assert body['result']['hosts'][0]['name']=='pocketoracle'
assert body['result']['hosts'][0]['reachability']=='online'
print('PASS: PocketOracle returned live metrics')

print('=== QUEUED HOMELAB SUMMARY ===')
code,body=fetch(QUEUE+'/v1/jobs',method='POST',obj={'tool':'homelab.summary','args':{}})
assert code==202 and body.get('ok') and len(body.get('job_id',''))==32,(code,body)
job_id=body['job_id']
for i in range(95):
    code,body=fetch(QUEUE+'/v1/jobs/'+job_id)
    assert code==200,(code,body)
    job=body['job']
    if job['state'] in ('completed','failed'):break
    time.sleep(.5)
else:raise AssertionError('Job timed out')
assert job['state']=='completed',job
result=job['result']
assert {x['name'] for x in result['hosts']}=={'pocketoracle','darkmatter','blackwall','calisto'}
assert result['counts']['online']>=1,result
print('PASS: queued background check finished and all four host entries returned')
for host in result['hosts']:
    print(f" - {host['name']}: {host['reachability']}" +
          (f" ({host['reason']})" if host.get('reason') else ''))

print('=== PREVIOUS TOOLS ===')
code,old=fetch(CORE,method='POST',obj={'tool':'nexus.health_summary','args':{}})
assert code==200 and len(old['result']['services'])==2, (code,old)
print('PASS: original Hermes / Alexa health check preserved')
print('NEXUS_V12_OK')

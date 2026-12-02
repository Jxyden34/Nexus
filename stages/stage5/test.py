#!/usr/bin/env python3
"""Non-secret end-to-end tests for Stage 5 gateway and Stage 4 job worker."""
import json
import re
import sqlite3
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = 'http://127.0.0.1:8772'


def fetch(path, method='GET', obj=None, token=None):
    headers={'Content-Type':'application/json'}
    if token:
        headers['Authorization']='Bearer '+token
    req=urllib.request.Request(BASE+path,
        data=json.dumps(obj).encode() if obj is not None else None,
        method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=4) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def read_edge_token():
    data=Path.home().joinpath('.config/nexus/edge.env').read_text()
    match=re.search(r'^NEXUS_EDGE_TOKEN=(.+)$',data,re.M)
    assert match, 'Missing edge token'
    return match.group(1).strip()


def main():
    token=read_edge_token()
    print('=== 1. GATEWAY READINESS ===')
    for _ in range(40):
        try:
            code,res=fetch('/health')
            if code==200 and res.get('status')=='ok':
                break
        except (urllib.error.URLError,TimeoutError,OSError):
            pass
        time.sleep(0.25)
    else:
        raise RuntimeError('Gateway not ready after restart')
    print('PASS: Gateway healthy')

    print('=== 2. AUTH & ROUTING ===')
    job={'tool':'nexus.health_summary','args':{}}
    assert fetch('/v1/jobs','POST',job)[0]==401
    assert fetch('/v1/jobs','POST',job,'wrong-token')[0]==401
    assert fetch('/v1/jobs/'+'0'*32)[0]==401
    assert fetch('/v1/jobs','POST',{'tool':'system.exec','args':{}},token)[0]==403
    assert fetch('/v1/jobs','POST',{'tool':'nexus.service_status','args':{'service':'sshd.service'}},token)[0]==400
    assert fetch('/unrecognised','POST',job,token)[0]==404
    print('PASS: Unauthorised/unknown requests blocked')

    print('=== 3. QUEUE THROUGH EDGE ===')
    code,data=fetch('/v1/jobs','POST',job,token)
    assert code==202, (code,data)
    job_id=data['job_id']
    for _ in range(30):
        code,data=fetch('/v1/jobs/'+job_id,token=token)
        assert code==200,(code,data)
        if data['job']['state'] in ('completed','failed'):
            break
        time.sleep(0.5)
    assert data['job']['state']=='completed',data
    assert len(data['job']['result']['services'])==2,data
    print('PASS: Job completed through gateway and restricted worker')

    print('=== 4. ORIGINAL BRIDGE ===')
    with urllib.request.urlopen('http://127.0.0.1:8765/health',timeout=3) as response:
        assert response.status==200
    print('PASS: Original Alexa bridge still healthy')

    print('=== 5. LOOPBACK LISTENER ===')
    with open('/proc/net/tcp') as fd:
        ports=[line.strip().split()[1] for line in fd.readlines()[1:] if line.strip().split()[1].endswith(':2244')]
    assert ports and all(p=='0100007F:2244' for p in ports),ports
    print('PASS: Gateway bound to 127.0.0.1:8772')

    print('=== 6. ALL SERVICES ===')
    for unit in ('hermes-gateway.service','hermes-alexa.service','nexus-core.service','nexus-queue.service','nexus-worker.service','nexus-edge.service'):
        p=subprocess.run(['systemctl','--user','is-active',unit],capture_output=True,text=True)
        assert p.returncode==0 and p.stdout.strip()=='active',(unit,p.stdout)
    print('PASS: All six services active')
    print('STAGE5_LOCAL_OK')

if __name__=='__main__':
    main()

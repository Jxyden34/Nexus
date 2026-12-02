#!/usr/bin/env python3
"""Nexus 1.2 read-only monitoring of a *fixed* four-machine inventory.

No caller-provided commands, hosts, credentials, URLs or executable paths.
SSH connects in BatchMode and requires pre-trusted host keys.
"""
import concurrent.futures
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone

CONFIG = Path.home() / '.config' / 'nexus' / 'hosts.json'
NAMES = ('pocketoracle', 'darkmatter', 'blackwall', 'calisto')
SSH_PATTERN = re.compile(r'(?=.{1,180}\Z)(?:[A-Za-z_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9_.:-]*\Z')

# Copied verbatim to each host over SSH standard input. The role argument is one of
# the four hardcoded names. Never accept commands or hostnames from Alexa input.
PROBE = r'''
import json,os,subprocess,sys,shutil,urllib.request
profile=sys.argv[1]
if profile not in ('pocketoracle','darkmatter','blackwall','calisto'):
    raise SystemExit(2)
def command(argv, timeout=3):
    try:
        p=subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
        if p.returncode != 0: return {'status':'unavailable','reason':'not_installed_or_access_denied'}
        return {'status':'ok','output':p.stdout[:100000] if argv[:2] == ['kubectl','get'] else p.stdout[:2500]}
    except (OSError,subprocess.TimeoutExpired):
        return {'status':'unavailable','reason':'command_unavailable'}
def local_http(url):
    try:
        with urllib.request.urlopen(url,timeout=2) as r:
            return {'status':'ok' if r.status == 200 else 'warning','http':r.status}
    except Exception:
        return {'status':'unavailable'}
result={'name':profile,'reachability':'online','metrics':{},'checks':{}}
try:
    mem={}
    for line in open('/proc/meminfo'):
        if ':' in line:
            k,v=line.split(':',1)
            if k in ('MemTotal','MemAvailable'):mem[k]=int(v.strip().split()[0])
    if mem.get('MemTotal') and 'MemAvailable' in mem:
        result['metrics']['memory_percent']=round((1-mem['MemAvailable']/mem['MemTotal'])*100,1)
    d=shutil.disk_usage('/')
    result['metrics']['root_disk_percent']=round(d.used/d.total*100,1)
    result['metrics']['load_1min']=round(os.getloadavg()[0],2)
except (OSError,ValueError,ZeroDivisionError):pass
if profile=='pocketoracle':
    for service in ('hermes-gateway.service','hermes-alexa.service','nexus-core.service','nexus-queue.service','nexus-worker.service','nexus-edge.service'):
        info=command(['systemctl','--user','is-active',service],2)
        state=info.get('output','').strip() if info['status']=='ok' else 'unavailable'
        result['checks'][service]={'status':'ok' if state=='active' else 'warning' if state in ('inactive','failed') else 'unavailable','state':state}
if profile in ('darkmatter','blackwall'):
    d=command(['docker','ps','--format','{{.Names}}|{{.Status}}'],4)
    if d['status']=='ok':
        rows=[x.split('|',1) for x in d['output'].splitlines() if '|' in x]
        result['checks']['docker']={'status':'ok','running_count':len(rows),'containers':[{'name':a[:80],'status':b[:100]} for a,b in rows[:16]]}
    else:result['checks']['docker']={'status':'unavailable','reason':'docker_permission_or_binary'}
if profile=='darkmatter':
    g=command(['nvidia-smi','--query-gpu=name,memory.used,memory.total,utilization.gpu','--format=csv,noheader,nounits'],5)
    if g['status']=='ok':
        result['checks']['gpus']={'status':'ok','devices':[x.strip() for x in g['output'].splitlines()][:4]}
    else:result['checks']['gpus']={'status':'unavailable','reason':'nvidia_smi_unavailable'}
    result['checks']['ollama']=local_http('http://127.0.0.1:11434/api/tags')
if profile=='calisto':
    k=command(['kubectl','get','nodes','-o','json','--request-timeout=4s'],6)
    if k['status']=='ok':
        try:
            obj=json.loads(k['output']); items=obj.get('items',[])
            nodes=[]
            for item in items[:10]:
                conds=item.get('status',{}).get('conditions',[])
                ready=next((c.get('status') for c in conds if c.get('type')=='Ready'),'Unknown')
                nodes.append({'name':item.get('metadata',{}).get('name','unknown'),'ready':ready})
            result['checks']['k3s']={'status':'ok' if nodes and all(n['ready']=='True' for n in nodes) else 'warning','nodes':nodes}
        except (ValueError,TypeError,KeyError):result['checks']['k3s']={'status':'unavailable','reason':'invalid_kubectl_output'}
    else:result['checks']['k3s']={'status':'unavailable','reason':'kubectl_not_accessible'}
    result['checks']['grafana']=local_http('http://127.0.0.1:3000/api/health')
print(json.dumps(result,separators=(',',':')))
'''


def config():
    if not CONFIG.is_file():
        raise RuntimeError('homelab_config_missing')
    data = json.loads(CONFIG.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or set(data) != set(NAMES):
        raise RuntimeError('homelab_config_invalid')
    return data


def check_host(name, cfg):
    if name not in NAMES:
        raise PermissionError('Host is not in the approved inventory')
    if name == 'pocketoracle':
        argv = [sys.executable, '-', name]
    else:
        entry = cfg[name]
        if not isinstance(entry, dict):
            return {'name':name,'reachability':'unavailable','reason':'invalid_host_config'}
        if entry.get('enabled') is not True:
            return {'name':name,'reachability':'not_configured'}
        target=entry.get('ssh_target','')
        if not isinstance(target,str) or not SSH_PATTERN.fullmatch(target) or target.startswith('-'):
            return {'name':name,'reachability':'not_configured'}
        argv = ['ssh', '-F', str(Path.home() / '.ssh' / 'config'), '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'ConnectTimeout=4', '-o', 'ConnectionAttempts=1',
                '-o', 'ForwardAgent=no', '-o', 'ClearAllForwardings=yes',
                '-o', 'PermitLocalCommand=no', '-o', 'ServerAliveInterval=3',
                '-o', 'ServerAliveCountMax=1', target, 'python3', '-', name]
    try:
        p = subprocess.run(argv, input=PROBE, capture_output=True, text=True, timeout=23, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {'name':name,'reachability':'unavailable','reason':'ssh_or_probe_timeout'}
    if p.returncode:
        stderr=p.stderr.lower()
        reason=('host_key_not_trusted' if 'host key verification failed' in stderr or 'host key is unknown' in stderr
                else 'ssh_auth_or_connection_failed' if name != 'pocketoracle' else 'local_probe_failed')
        return {'name':name,'reachability':'unavailable','reason':reason}
    try:
        data=json.loads(p.stdout)
        if data.get('name') != name or data.get('reachability') != 'online' or not isinstance(data.get('checks'),dict):
            raise ValueError('Invalid probe response')
        return data
    except (ValueError,TypeError,AttributeError):
        return {'name':name,'reachability':'unavailable','reason':'probe_response_invalid'}


def run(name=None):
    cfg = config()
    names = [name] if name else list(NAMES)
    if any(n not in NAMES for n in names):
        raise PermissionError('Host not allowlisted')
    # Concurrent probes prevent a nonresponsive machine delaying the entire queue.
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda n:check_host(n,cfg),names))
    counts={state:sum(h['reachability']==state for h in results)
            for state in ('online','unavailable','not_configured')}
    return {'checked_at':datetime.now(timezone.utc).isoformat(), 'hosts':results, 'counts':counts}

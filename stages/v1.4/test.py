#!/usr/bin/env python3
"""On-device v1.3 integration test: dynamic configured host allowlist."""
import json
from pathlib import Path
import time
import urllib.error
import urllib.request
from nexus_homelab import config

CORE="http://127.0.0.1:8770/v1/tools/call"
QUEUE="http://127.0.0.1:8771"
hosts=config()
local_names=[n for n,e in hosts.items() if e.get("local","ssh_target" not in e) and e["enabled"]]
assert local_names,"Configure at least one enabled local monitoring host"
local=local_names[0]
token=next((line.partition("=")[2].strip()
            for line in (Path.home()/".config/nexus/core.env").read_text().splitlines()
            if line.startswith("NEXUS_API_KEY=")),"")
assert len(token)>=32

def fetch(url,method="GET",obj=None,auth=True):
    payload=json.dumps(obj).encode() if obj is not None else None
    headers={"Content-Type":"application/json"}
    if auth: headers["Authorization"]="Bearer "+token
    request=urllib.request.Request(url,data=payload,method=method,headers=headers)
    try:
        with urllib.request.urlopen(request,timeout=40 if url==CORE else 5) as response:
            return response.status,json.load(response)
    except urllib.error.HTTPError as exc:
        return exc.code,json.loads(exc.read().decode())

for port in (8770,8771):
    for attempt in range(40):
        try:
            status,data=fetch(f"http://127.0.0.1:{port}/health",auth=False)
            if status==200 and data["status"]=="ok": break
        except (OSError,urllib.error.URLError):
            pass
        time.sleep(.25)
    else:
        raise AssertionError(f"Port {port} not ready")
print("PASS Core and Queue healthy")

status,_=fetch(CORE,method="POST",obj={"tool":"homelab.summary","args":{}},auth=False)
assert status==401,status
status,_=fetch(CORE,method="POST",obj={"tool":"homelab.reboot","args":{}})
assert status==403,status
status,_=fetch(QUEUE+"/v1/jobs",method="POST",obj={"tool":"homelab.host_status","args":{"host":"invalid-host-never-configured"}})
assert status in (400,403),status
print("PASS token and host allowlist enforcement")

status,body=fetch(CORE,method="POST",obj={"tool":"homelab.host_status","args":{"host":local}})
assert status==200 and body.get("ok") and body["result"]["hosts"][0]["reachability"]=="online"
print("PASS local host probe:",local)

status,result=fetch(CORE,method="POST",obj={"tool":"homelab.query","args":{"query":"How is "+hosts[local].get("label",local)+"?"}})
assert status==200 and result["ok"],(status,result)
assert result["result"]["host"]==local and result["result"]["status"]=="ok",result
print("PASS natural-language monitoring query")


status,body=fetch(QUEUE+"/v1/jobs",method="POST",obj={"tool":"homelab.summary","args":{}})
assert status==202 and body.get("ok") and len(body.get("job_id",""))==32
job_id=body["job_id"]
for attempt in range(95):
    status,body=fetch(QUEUE+"/v1/jobs/"+job_id)
    assert status==200
    job=body["job"]
    if job["state"] in ("completed","failed"): break
    time.sleep(.5)
else:
    raise AssertionError("Job timeout")
assert job["state"]=="completed",job
result=job["result"]
assert {host["name"] for host in result["hosts"]}==set(hosts),result
assert len(result["hosts"])==len(hosts)
print("PASS queued dynamic inventory")
for host in result["hosts"]:
    print(" -",host["name"],host["reachability"])
    if hosts[host["name"]]["enabled"] and host["reachability"]!="online":
        print("WARNING: enabled host not reachable:",host["name"])

status,old=fetch(CORE,method="POST",obj={"tool":"nexus.health_summary","args":{}})
assert status==200 and len(old["result"]["services"])==2
print("PASS existing Hermes/Alexa health tool preserved")
print("NEXUS_V14_OK")

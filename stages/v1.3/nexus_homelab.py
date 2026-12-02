#!/usr/bin/env python3
"""Config-driven, read-only host monitoring for Nexus.

The local configuration is the allowlist. Voice requests cannot choose an SSH
target, a command, a URL, a service, or a monitoring plugin.
"""
import base64
import concurrent.futures
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import re
import subprocess
import sys

CONFIG = Path.home() / ".config" / "nexus" / "hosts.json"
MAX_HOSTS = 8
CHECKS = frozenset(("services", "system_services", "docker", "nvidia", "ollama", "kubernetes", "grafana", "http", "tcp", "mounts"))
HOST_PATTERN = re.compile(r"[a-z][a-z0-9_-]{0,31}\Z")
LABEL_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}\Z")
SSH_PATTERN = re.compile(r"(?=.{1,180}\Z)(?:[A-Za-z_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9_.:-]*\Z")
SERVICE_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,78}\.service\Z")

# This script is sent to the remote interpreter over SSH stdin. Its parameters
# are base64-encoded validated JSON, not shell commands.
PROBE = r'''
import base64,json,os,shutil,subprocess,sys,urllib.request,urllib.error,socket

settings=json.loads(base64.urlsafe_b64decode(sys.argv[1]+"==="))
name=settings["name"]
label=settings["label"]
checks=set(settings["checks"])
services=settings["services"]
system_services=settings["system_services"]
http_checks=settings["http_checks"]
tcp_checks=settings["tcp_checks"]
mounts=settings["mounts"]

def command(argv, timeout=3):
    try:
        p=subprocess.run(argv,capture_output=True,text=True,timeout=timeout,check=False)
        if p.returncode: return {"status":"unavailable","reason":"not_installed_or_access_denied"}
        return {"status":"ok","output":p.stdout[:100000] if argv[:2]==["kubectl","get"] else p.stdout[:2500]}
    except (OSError,subprocess.TimeoutExpired):
        return {"status":"unavailable","reason":"command_unavailable"}

def local_http(url):
    try:
        with urllib.request.urlopen(url,timeout=2) as response:
            return {"status":"ok" if response.status==200 else "warning","http":response.status}
    except Exception:
        return {"status":"unavailable"}

result={"name":name,"label":label,"reachability":"online","metrics":{},"checks":{}}
try:
    mem={}
    for line in open("/proc/meminfo"):
        if ":" in line:
            key,value=line.split(":",1)
            if key in ("MemTotal","MemAvailable"):
                mem[key]=int(value.strip().split()[0])
    if mem.get("MemTotal") and "MemAvailable" in mem:
        result["metrics"]["memory_percent"]=round((1-mem["MemAvailable"]/mem["MemTotal"])*100,1)
    disk=shutil.disk_usage("/")
    result["metrics"]["root_disk_percent"]=round(disk.used/disk.total*100,1)
    result["metrics"]["load_1min"]=round(os.getloadavg()[0],2)
except (OSError,ValueError,ZeroDivisionError):
    pass

if "services" in checks:
    for service in services:
        info=command(["systemctl","--user","is-active",service],2)
        state=info.get("output","").strip() if info["status"]=="ok" else "unavailable"
        result["checks"][service]={"status":"ok" if state=="active" else "warning" if state in ("failed","inactive") else "unavailable","state":state}

if "docker" in checks:
    info=command(["docker","ps","--format","{{.Names}}|{{.Status}}"],4)
    if info["status"]=="ok":
        rows=[line.split("|",1) for line in info["output"].splitlines() if "|" in line]
        result["checks"]["docker"]={"status":"ok","running_count":len(rows),"containers":[{"name":a[:80],"status":b[:100]} for a,b in rows[:16]]}
    else:
        result["checks"]["docker"]={"status":"unavailable","reason":"docker_permission_or_binary"}

if "nvidia" in checks:
    info=command(["nvidia-smi","--query-gpu=name,memory.used,memory.total,utilization.gpu","--format=csv,noheader,nounits"],5)
    result["checks"]["gpus"]=({"status":"ok","devices":[x.strip() for x in info["output"].splitlines()][:4]}
        if info["status"]=="ok" else {"status":"unavailable","reason":"nvidia_smi_unavailable"})

if "ollama" in checks:
    result["checks"]["ollama"]=local_http("http://127.0.0.1:11434/api/tags")

if "kubernetes" in checks:
    info=command(["kubectl","get","nodes","-o","json","--request-timeout=4s"],6)
    if info["status"]=="ok":
        try:
            nodes=[]
            for item in json.loads(info["output"]).get("items",[])[:10]:
                conditions=item.get("status",{}).get("conditions",[])
                ready=next((c.get("status") for c in conditions if c.get("type")=="Ready"),"Unknown")
                nodes.append({"name":item.get("metadata",{}).get("name","unknown"),"ready":ready})
            result["checks"]["k3s"]={"status":"ok" if nodes and all(n["ready"]=="True" for n in nodes) else "warning","nodes":nodes}
        except (ValueError,TypeError,KeyError):
            result["checks"]["k3s"]={"status":"unavailable","reason":"invalid_kubectl_output"}
    else:
        result["checks"]["k3s"]={"status":"unavailable","reason":"kubectl_not_accessible"}

if "grafana" in checks:
    result["checks"]["grafana"]=local_http("http://127.0.0.1:3000/api/health")


if "system_services" in checks:
    for service in system_services:
        info=command(["systemctl","is-active",service],2)
        state=info.get("output","").strip() if info["status"]=="ok" else "unavailable"
        result["checks"]["system:"+service]={"status":"ok" if state=="active" else "warning" if state in ("failed","inactive") else "unavailable","state":state}

if "mounts" in checks:
    for mount in mounts:
        try:
            stats=shutil.disk_usage(mount)
            result["checks"]["disk:"+mount]={"status":"ok","used_percent":round(100*stats.used/stats.total,1)}
        except (OSError,ValueError,ZeroDivisionError):
            result["checks"]["disk:"+mount]={"status":"unavailable"}

if "tcp" in checks:
    for item in tcp_checks:
        try:
            with socket.create_connection((item["host"],item["port"]),timeout=2):
                result["checks"]["tcp:"+item["name"]]={"status":"ok"}
        except (OSError,TimeoutError):
            result["checks"]["tcp:"+item["name"]]={"status":"warning","reason":"connection_failed"}

if "http" in checks:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,request,fp,code,msg,headers,url):
            return None
    opener=urllib.request.build_opener(NoRedirect)
    for item in http_checks:
        try:
            request=urllib.request.Request(item["url"],method="GET",headers={"User-Agent":"NexusMonitor/1.0"})
            with opener.open(request,timeout=3) as response:
                result["checks"]["http:"+item["name"]]={"status":"ok" if 200<=response.status<400 else "warning","http":response.status}
        except urllib.error.HTTPError as exc:
            result["checks"]["http:"+item["name"]]={"status":"warning","http":exc.code}
        except Exception:
            result["checks"]["http:"+item["name"]]={"status":"unavailable"}

print(json.dumps(result,separators=(",",":")))
'''


def config():
    """Load the locally owned host allowlist; reject ambiguous/unsafe entries."""
    if not CONFIG.is_file():
        raise RuntimeError("homelab_config_missing")
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not (1 <= len(data) <= MAX_HOSTS):
        raise RuntimeError("homelab_config_invalid")
    local_count = 0
    for name, entry in data.items():
        if not isinstance(name, str) or not HOST_PATTERN.fullmatch(name):
            raise RuntimeError("invalid_host_name")
        if not isinstance(entry, dict) or set(entry) - {"enabled","local","label","ssh_target","checks","services","system_services","http_checks","tcp_checks","mounts"}:
            raise RuntimeError("invalid_host_config")
        if not isinstance(entry.get("enabled"), bool):
            raise RuntimeError("invalid_host_enabled")
        label = entry.get("label", name.replace("-", " ").title())
        if not isinstance(label, str) or not LABEL_PATTERN.fullmatch(label):
            raise RuntimeError("invalid_host_label")
        local = entry.get("local", "ssh_target" not in entry)
        if not isinstance(local, bool):
            raise RuntimeError("invalid_host_local")
        if local:
            local_count += 1
            if "ssh_target" in entry:
                raise RuntimeError("local_host_must_not_have_ssh_target")
        else:
            target = entry.get("ssh_target", "")
            if not isinstance(target,str) or not SSH_PATTERN.fullmatch(target) or target.startswith("-"):
                raise RuntimeError("invalid_ssh_target")
        checks = entry.get("checks", [])
        if not isinstance(checks, list) or len(checks) > len(CHECKS) or any(not isinstance(c,str) or c not in CHECKS for c in checks) or len(set(checks)) != len(checks):
            raise RuntimeError("invalid_host_checks")
        services = entry.get("services", [])
        if (not isinstance(services, list) or len(services) > 8
                or any(not isinstance(s,str) or not SERVICE_PATTERN.fullmatch(s) for s in services)
                or len(set(services)) != len(services) or (services and "services" not in checks)):
            raise RuntimeError("invalid_host_services")

        for field, plugin in (("system_services","system_services"),("mounts","mounts"),
                              ("http_checks","http"),("tcp_checks","tcp")):
            value=entry.get(field,[])
            if not isinstance(value,list) or len(value)>8 or (value and plugin not in checks):
                raise RuntimeError("invalid_host_"+field)
        system_services=entry.get("system_services",[])
        if any(not isinstance(v,str) or not SERVICE_PATTERN.fullmatch(v) for v in system_services):
            raise RuntimeError("invalid_system_services")
        mounts=entry.get("mounts",[])
        if any(not isinstance(v,str) or not re.fullmatch(r"/[A-Za-z0-9_./-]{0,160}",v)
               or ".." in v.split("/") for v in mounts):
            raise RuntimeError("invalid_mounts")
        http_checks=entry.get("http_checks",[])
        tcp_checks=entry.get("tcp_checks",[])
        labels=[]
        for item in http_checks:
            if not isinstance(item,dict) or set(item)!={"name","url"}:
                raise RuntimeError("invalid_http_check")
            check_name,endpoint=item["name"],item["url"]
            if not isinstance(check_name,str) or not HOST_PATTERN.fullmatch(check_name) or not isinstance(endpoint,str) or len(endpoint)>300:
                raise RuntimeError("invalid_http_check")
            try:
                url=urlsplit(endpoint)
                if url.port is not None and not (1<=url.port<=65535):
                    raise ValueError("port out of range")
            except ValueError:
                raise RuntimeError("invalid_http_url") from None
            if (url.scheme not in ("http","https") or not url.hostname or url.username or url.password
                    or url.fragment or url.hostname in ("0.0.0.0","::")):
                raise RuntimeError("invalid_http_url")
            if url.scheme=="http" and url.hostname not in ("localhost","127.0.0.1","::1"):
                raise RuntimeError("http_requires_loopback_or_https")
            labels.append(check_name)
        for item in tcp_checks:
            if not isinstance(item,dict) or set(item)!={"name","host","port"}:
                raise RuntimeError("invalid_tcp_check")
            if (not isinstance(item["name"],str) or not HOST_PATTERN.fullmatch(item["name"])
                    or not isinstance(item["host"],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]{0,99}",item["host"])
                    or type(item["port"]) is not int or not 1<=item["port"]<=65535):
                raise RuntimeError("invalid_tcp_check")
            labels.append(item["name"])
        if len(set(labels))!=len(labels):
            raise RuntimeError("duplicate_check_name")
    if local_count > 1:
        raise RuntimeError("only_one_local_host_supported")
    return data


def slug(value):
    return re.sub(r"[^a-z0-9]+","-",value.lower()).strip("-")

def resolve_host(value):
    """Resolve only an explicitly configured ID or display label."""
    if not isinstance(value,str) or len(value)>80:
        raise PermissionError("Host not allowlisted")
    alias=slug(value)
    hosts=config()
    matches=[name for name,entry in hosts.items()
             if alias in (slug(name),slug(entry.get("label",name.replace("-", " ").title())))]
    if len(matches)!=1:
        raise PermissionError("Host not allowlisted")
    return matches[0]

def allowed_hosts():
    return frozenset(config())


def check_host(name, entry):
    label = entry.get("label", name.replace("-", " ").title())
    if not entry["enabled"]:
        return {"name":name,"label":label,"reachability":"not_configured"}
    settings = {"name":name,"label":label,"checks":entry.get("checks",[]),
                "services":entry.get("services",[]),"system_services":entry.get("system_services",[]),
                "http_checks":entry.get("http_checks",[]),"tcp_checks":entry.get("tcp_checks",[]),
                "mounts":entry.get("mounts",[])}
    arg = base64.urlsafe_b64encode(json.dumps(settings,separators=(",",":")).encode()).decode().rstrip("=")
    local = entry.get("local", "ssh_target" not in entry)
    if local:
        argv = [sys.executable, "-", arg]
    else:
        argv = ["ssh","-F",str(Path.home()/".ssh"/"config"),"-T",
                "-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
                "-o","ConnectTimeout=4","-o","ConnectionAttempts=1",
                "-o","ForwardAgent=no","-o","ClearAllForwardings=yes",
                "-o","PermitLocalCommand=no","-o","ServerAliveInterval=3",
                "-o","ServerAliveCountMax=1",entry["ssh_target"],"python3","-",arg]
    try:
        proc = subprocess.run(argv,input=PROBE,capture_output=True,text=True,timeout=23,check=False)
    except (OSError,subprocess.TimeoutExpired):
        return {"name":name,"label":label,"reachability":"unavailable","reason":"ssh_or_probe_timeout"}
    if proc.returncode:
        err = proc.stderr.lower()
        reason = ("host_key_not_trusted" if "host key verification failed" in err
                  else "ssh_auth_or_connection_failed" if not local and proc.returncode==255
                  else "remote_probe_failed" if not local else "local_probe_failed")
        return {"name":name,"label":label,"reachability":"unavailable","reason":reason}
    try:
        data = json.loads(proc.stdout)
        if data.get("name") != name or data.get("reachability") != "online" or not isinstance(data.get("checks"),dict):
            raise ValueError("invalid_probe")
        return data
    except (ValueError,TypeError,AttributeError):
        return {"name":name,"label":label,"reachability":"unavailable","reason":"probe_response_invalid"}


def run(name=None):
    hosts = config()
    if name is not None:
        name = resolve_host(name)
    names = [name] if name is not None else list(hosts)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(MAX_HOSTS,len(names))) as pool:
        results=list(pool.map(lambda n:check_host(n,hosts[n]),names))
    counts={state:sum(h["reachability"]==state for h in results)
            for state in ("online","unavailable","not_configured")}
    return {"checked_at":datetime.now(timezone.utc).isoformat(),"hosts":results,"counts":counts}

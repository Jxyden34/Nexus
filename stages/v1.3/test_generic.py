#!/usr/bin/env python3
"""Self-contained v1.3 tests; no network or live configuration required."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import nexus_homelab as mon
import queue_common as queue

valid={
    "controller":{"enabled":True,"local":True,"label":"Main Server","checks":[]},
    "gpu-node":{"enabled":False,"label":"GPU Server","ssh_target":"monitor@gpu.example.internal","checks":["docker","nvidia"]}
}
def validate(data):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"hosts.json"
        path.write_text(json.dumps(data))
        with patch.object(mon,"CONFIG",path):
            return mon.config()
assert set(validate(valid))=={"controller","gpu-node"}
with tempfile.TemporaryDirectory() as folder:
    path=Path(folder)/"hosts.json"
    path.write_text(json.dumps(valid))
    with patch.object(mon,"CONFIG",path):
        assert queue.validate_tool("homelab.host_status",{"host":"gpu-node"})
        try:
            queue.validate_tool("homelab.host_status",{"host":"other"})
        except ValueError:
            pass
        else:
            raise AssertionError("unknown hosts must be rejected")
        result=mon.run("controller")
        assert result["hosts"][0]["reachability"]=="online"
        assert result["hosts"][0]["label"]=="Main Server"
        assert result["hosts"][0]["metrics"],result
        assert mon.run()["counts"]["not_configured"]==1
for change in (
    {"controller":{"enabled":True,"local":True},"other":{"enabled":True,"local":True}},
    {"controller":{"enabled":True,"local":True,"checks":["shell"]}},
    {"controller":{"enabled":True,"local":True,"ssh_target":"monitor@foo"}},
    {"controller":{"enabled":True,"local":True,"checks":["services"],"services":["../../some.service"]}},
    {"controller":{"enabled":True,"local":False,"ssh_target":"-ProxyCommand=sh"}},
):
    try:
        validate(change)
    except RuntimeError:
        pass
    else:
        raise AssertionError("unsafe configuration accepted: "+repr(change))
print("NEXUS_GENERIC_CONFIG_OK")

#!/usr/bin/env python3
"""Offline natural-query tests with mocked monitoring responses."""
import unittest
from unittest.mock import patch
import nexus_natural as natural

HOSTS = {
    "darkmatter": {"enabled": True, "label": "DarkMatter", "checks": ["nvidia", "ollama"]},
    "apps-node": {"enabled": True, "label": "Application Server", "checks": ["docker"]},
    "cold-storage": {"enabled": False, "label": "Storage Box", "checks": []},
}
def response(name):
    item = {"name": name, "label": HOSTS[name]["label"],
            "reachability": "not_configured" if not HOSTS[name]["enabled"] else "online",
            "metrics": {"memory_percent": 65, "root_disk_percent": 30, "load_1min": 1.1},
            "checks": {"gpus": {"status": "ok", "devices": ["RTX 3060, 3000, 12000, 42"]},
                       "ollama": {"status": "ok"},
                       "docker": {"status": "ok", "running_count": 1,
                                  "containers": [{"name": "Jellyfin", "status": "Up 2 hours"}]}}}
    return {"hosts": [item]}

class NaturalTests(unittest.TestCase):
    def setUp(self):
        p = patch.object(natural, "config", return_value=HOSTS); p.start(); self.addCleanup(p.stop)
        p = patch.object(natural, "monitor", side_effect=response); p.start(); self.addCleanup(p.stop)

    def test_named_host(self):
        result=natural.answer("How's DarkMatter doing?")
        self.assertEqual(result["host"], "darkmatter")
        self.assertIn("65%", result["summary"])
    def test_followup(self):
        result=natural.answer("What about its GPUs?", "How's DarkMatter?")
        self.assertEqual(result["focus"], "gpus")
        self.assertIn("RTX 3060", result["summary"])
    def test_unknown(self):
        result=natural.answer("How is the moon?")
        self.assertEqual(result["status"], "not_recognised")
    def test_multi_host_rejected(self):
        self.assertEqual(natural.answer("DarkMatter and Application Server status")["status"], "ambiguous")
    def test_disabled(self):
        self.assertEqual(natural.answer("Check Storage Box")["host"], "cold-storage")
        self.assertIn("disabled", natural.answer("Check Storage Box")["summary"])
    def test_untrusted_commands_never_execute(self):
        self.assertEqual(natural.answer("Check DarkMatter; rm -rf /")["status"], "ok")
    def test_named_container(self):
        self.assertIn("Jellyfin", natural.answer("Is Jellyfin running on DarkMatter?")["summary"])
    def test_long_query_rejected(self):
        with self.assertRaises(ValueError): natural.answer("x"*251)

if __name__=="__main__":
    unittest.main()

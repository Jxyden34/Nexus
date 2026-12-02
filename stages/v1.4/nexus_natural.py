#!/usr/bin/env python3
"""Deterministic read-only natural-language server diagnostics.

The utterance selects ONLY a server already allowlisted in local hosts.json,
and a diagnostic view. It never becomes a command, hostname, URL or process
argument. This is intentionally not an unrestricted remote agent.
"""
import re
from nexus_homelab import config, run as monitor

MAX_QUERY = 250
MAX_CONTEXT = 250

FOCUS_RULES = (
    ("gpus", r"\b(gpu|gpus|graphics|vram|nvidia|video memory)\b"),
    ("ollama", r"\b(ollama|language model|ai model|models)\b"),
    ("docker", r"\b(docker|container|containers)\b"),
    ("k3s", r"\b(kubernetes|k3s|k8s|cluster|kubectl)\b"),
    ("grafana", r"\b(grafana|dashboard)\b"),
    ("services", r"\b(service|services|systemd|hermes|gateway|bridge)\b"),
    ("memory", r"\b(memory|ram)\b"),
    ("disk", r"\b(disk|storage|filesystem|space)\b"),
    ("load", r"\b(cpu|processor|load)\b"),
)
ALLOWED_STATES = {"online", "unavailable", "not_configured"}


def _clean(text, max_length):
    if not isinstance(text, str) or not text.strip() or len(text) > max_length or any(ord(ch) < 32 for ch in text):
        raise ValueError("invalid_query")
    return text.strip()


def find_host(utterance, hosts):
    """Find an exact word/phrase match for a configured alias or label."""
    words = utterance.casefold()
    found = set()
    for name, cfg in hosts.items():
        aliases = (name.replace("-", " ").replace("_", " "), name, cfg.get("label", ""))
        for alias in aliases:
            if not alias:
                continue
            if re.search(r"(?<!\w)" + re.escape(alias.casefold()) + r"(?!\w)", words):
                found.add(name)
                break
    return found


def _focus(utterance):
    for focus, pattern in FOCUS_RULES:
        if re.search(pattern, utterance.casefold()):
            return focus
    return "overview"


def _metric(value, suffix):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return "unavailable"
    return f"{value}{suffix}"


def speak(host, focus, utterance=""):
    label = host.get("label") or host["name"]
    state = host.get("reachability")
    if state == "not_configured":
        return f"{label} is in my monitoring list, but checking it is disabled."
    if state != "online":
        return f"I couldn't check {label} right now. That doesn't prove the server is offline."

    metrics = host.get("metrics") or {}
    checks = host.get("checks") or {}
    # Detect references to configured service names or already-reported
    # Docker containers. The text never becomes an executable command.
    query = utterance.casefold()
    if focus == "overview":
        if any(isinstance(check, dict) and
               any(isinstance(container, dict) and
                   re.search(r"(?<!\\w)" + re.escape(str(container.get("name", "")).casefold()) + r"(?!\\w)", query)
                   for container in check.get("containers", [])[:16])
               for key, check in checks.items() if key == "docker"):
            focus = "docker"
        elif any(key.endswith(".service") and key.removesuffix(".service").casefold() in query
                 for key in checks):
            focus = "services"
    if focus == "memory":
        return f"{label} is responding. Memory usage is {_metric(metrics.get('memory_percent'), '%')}."
    if focus == "disk":
        return f"{label} is responding. Root disk usage is {_metric(metrics.get('root_disk_percent'), '%')}."
    if focus == "load":
        return f"{label} is responding. One-minute system load is {_metric(metrics.get('load_1min'), '')}. This isn't a CPU utilisation percentage."

    key = {"gpus": "gpus", "ollama": "ollama", "docker": "docker",
           "k3s": "k3s", "grafana": "grafana"}.get(focus)
    if key:
        info = checks.get(key)
        if not isinstance(info, dict):
            return f"{label} is online, but the {focus} check isn't enabled for that server."
        if info.get("status") != "ok":
            return f"{label} is online, but I couldn't confirm the {focus} status."
        if focus == "gpus":
            devices = info.get("devices") or []
            details = "; ".join(str(device)[:110] for device in devices[:2])
            return f"{label} is responding. GPU data: {details or 'the query returned no devices'}."
        if focus == "docker":
            count = info.get("running_count")
            for container in info.get("containers", [])[:16]:
                name = container.get("name")
                if isinstance(name, str) and name.casefold() in query:
                    return f"{label} is responding. Docker lists {name} among its running containers."
            return f"{label} is responding. Docker reports {count if isinstance(count,int) else 'an unknown number of'} running containers."
        if focus == "k3s":
            nodes = info.get("nodes") or []
            ready = sum(n.get("ready") == "True" for n in nodes if isinstance(n, dict))
            return f"{label} is responding. Kubernetes reports {ready} ready nodes out of {len(nodes)}."
        return f"{label} is responding. The {focus} endpoint returned a healthy result."

    if focus == "services":
        known = {key: item for key, item in checks.items()
                 if isinstance(item, dict) and key.endswith(".service")}
        if not known:
            return f"{label} is responding, but systemd service checks aren't enabled."
        for service, details in known.items():
            if service.removesuffix(".service").casefold() in query:
                return f"{label} reports {service} as {details.get('state','unknown')}."
        failed = [key.removesuffix(".service") for key, val in known.items() if val.get("status") != "ok"]
        return (f"{label} is responding. {len(known)} configured services checked. " +
                (", ".join(failed[:3]) + " need attention." if failed else "No explicit service problems were reported."))

    warnings = [key for key, val in checks.items()
                if isinstance(val, dict) and val.get("status") == "warning"]
    spoken = f"{label} is online. Memory use is {_metric(metrics.get('memory_percent'), '%')}, and root disk use is {_metric(metrics.get('root_disk_percent'), '%')}."
    if warnings:
        spoken += " Warnings include " + ", ".join(warnings[:2]) + "."
    else:
        spoken += " No explicit warnings were reported by the configured checks."
    return spoken


def answer(query, context=None):
    utterance = _clean(query, MAX_QUERY)
    context_text = _clean(context, MAX_CONTEXT) if context is not None else ""
    hosts = config()  # host IDs, targets and plugins come only from owner-controlled local config
    candidates = find_host(utterance, hosts)
    if not candidates and context_text:
        candidates = find_host(context_text, hosts)
    if not candidates:
        return {"status": "not_recognised", "summary": "I couldn't identify an approved server in that question."}
    if len(candidates) > 1:
        return {"status": "ambiguous", "summary": "That question matches more than one configured server. Please name one."}
    name = next(iter(candidates))
    focus = _focus(utterance)
    report = monitor(name)
    item = report["hosts"][0]
    if item.get("name") != name or item.get("reachability") not in ALLOWED_STATES:
        raise RuntimeError("invalid_monitor_result")
    return {"status": "ok", "host": name, "focus": focus,
            "summary": speak(item, focus, utterance), "checked_at": report.get("checked_at")}

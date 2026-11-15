"""Component inventory generated from a deployment configuration (TASK-008
AC1, VER-018).

The configuration is a JSON file komy keeps outside the repository for
production (it names hosts and providers, never credentials). The
inventory lists every component with provider and location and fails when
any component that stores or processes personal data is outside Kenya.
`deploy/inventory.example.json` shows the shape with placeholder values.
"""
import json
from pathlib import Path

REQUIRED = [
    "application_host",
    "database",
    "backups_and_wal_archive",
    "application_logs",
    "ledger_store_primary",
    "ledger_store_copy",
    "sms_aggregator",
    "uptime_monitor",
    "alert_channels",
]


class InventoryProblem(Exception):
    pass


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check(config):
    """Returns (rows, problems)."""
    components = config.get("components", {})
    problems = []
    rows = []
    for name in REQUIRED:
        comp = components.get(name)
        if comp is None:
            problems.append(f"{name}: missing from the configuration")
            continue
        country = (comp.get("country") or "").upper()
        personal = bool(comp.get("stores_or_processes_personal_data"))
        rows.append({"component": name, "provider": comp.get("provider", ""), "location": comp.get("location", ""),
                     "country": country, "personal_data": personal})
        if personal and country != "KE":
            problems.append(f"{name}: stores or processes personal data outside Kenya ({country or 'unknown'})")
        if not comp.get("provider") or not comp.get("location"):
            problems.append(f"{name}: provider and location must be stated")
    for name in components:
        if name not in REQUIRED:
            comp = components[name]
            rows.append({"component": name, "provider": comp.get("provider", ""), "location": comp.get("location", ""),
                         "country": (comp.get("country") or "").upper(),
                         "personal_data": bool(comp.get("stores_or_processes_personal_data"))})
            if comp.get("stores_or_processes_personal_data") and (comp.get("country") or "").upper() != "KE":
                problems.append(f"{name}: stores or processes personal data outside Kenya")
    return rows, problems


def render_markdown(config):
    rows, problems = check(config)
    lines = [
        f"# Component inventory: {config.get('environment', 'unknown')}",
        "",
        "| Component | Provider | Location | Country | Personal data |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [f"| {r['component']} | {r['provider']} | {r['location']} | {r['country']} | "
              f"{'yes' if r['personal_data'] else 'no'} |" for r in rows]
    lines += ["", "## Result", ""]
    lines += [f"- PROBLEM: {p}" for p in problems] or ["- Every personal-data component is in Kenya."]
    return "\n".join(lines) + "\n", problems

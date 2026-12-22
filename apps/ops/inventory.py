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


# ---------------------------------------------------------------------------
# TASK-048 (DEC-010, ADR-010, ADR-021 (6)): the exception path and the picture
# company's interim states, added after the check above and leaving every line
# of it as it was. `check` and `render_markdown` below take the names of the
# two functions above, so the command and its callers use the new versions.
#
# A component outside Kenya that holds personal data no longer fails when it
# carries an exception ("exception": {"reference": ..., "finding": "adequate"},
# the lawyer's written check of DEC-010) and is then shown as "allowed by
# exception". The picture company ("picture_company") takes its state from the
# status record instead (apps.planner.picture_status): "allowed by accepted
# risk until <deadline>", "allowed by exception", "not sending (no key)" or,
# off production, "not sending (stand-in only)" do not fail; every other state
# fails as before.
PICTURE_COMPONENT = "picture_company"

_check_before_exceptions = check
_last_states = {"config": None, "states": {}}
_render_before_exceptions = render_markdown


# The recorded exceptions (DEC-010, ADR-010): a component outside Kenya passes
# only when its exception reference appears here, in code, and the component's
# finding is "adequate". Each entry cites the lawyer-checked record and its
# date; only a release adds one, so a configuration file kept outside the
# repository cannot grant itself an exception. Empty until komy's approved
# records add entries (the real one for Claude waits for LP-P4).
EXCEPTIONS = {}  # reference -> {"record": the lawyer-checked record, "date": "YYYY-MM-DD"}


def _exception_found(comp):
    exception = comp.get("exception") or {}
    entry = EXCEPTIONS.get(str(exception.get("reference") or "").strip())
    return bool(entry and entry.get("record") and entry.get("date")
                and str(exception.get("finding") or "").strip().lower() == "adequate")


def component_states(config):
    """{component: (text, fails)} for the components that carry an exception
    and for the picture company."""
    states = {}
    for name, comp in config.get("components", {}).items():
        if name == PICTURE_COMPONENT:
            from apps.planner import picture_status

            states[name] = picture_status.inventory_state()
        elif comp.get("stores_or_processes_personal_data") and _exception_found(comp):
            states[name] = ("allowed by exception", False)
    return states


def check(config):  # noqa: F811 - the one check, now with the exception path
    """Returns (rows, problems); a component whose state does not fail has its
    outside-Kenya line removed, and each state is added to its row."""
    rows, problems = _check_before_exceptions(config)
    states = component_states(config)
    _last_states["config"], _last_states["states"] = config, states
    for row in rows:
        if row["component"] in states:
            row["state"] = states[row["component"]][0]
    allowed = tuple(f"{name}: stores or processes personal data outside Kenya"
                    for name, (_, fails) in states.items() if not fails)
    kept = [p for p in problems if not p.startswith(allowed)]
    kept += [f"{name}: {state}" for name, (state, fails) in states.items() if fails]
    return rows, kept


def render_markdown(config):  # noqa: F811 - the report, with the states shown
    _last_states["config"] = None
    text, problems = _render_before_exceptions(config)  # runs the new check above
    # reuse the states that check just computed, so the gate is read once per report
    states = _last_states["states"] if _last_states["config"] is config else component_states(config)
    if states:
        text += "\n## Exceptions and interim states\n\n" + "".join(
            f"- {name}: {state}\n" for name, (state, _) in states.items())
    return text, problems

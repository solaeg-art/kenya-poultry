"""TASK-013 (T-029) and TASK-014 (T-030) AC5: the compose file's db service
starts PostgreSQL with the three logging settings that keep a failing
statement's text, its detail lines and the error and warning lines
themselves out of the database server's log, and nothing else about the file
moved. Static checks of deploy/server/compose.yaml only: CI starts its own
PostgreSQL container, so the effective settings and the server's log output
are shown by the local runs in docs/evidence/TASK-013-evidence.md and TASK-014-evidence.md, not here.
Made-up data only.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPOSE = (ROOT / "deploy" / "server" / "compose.yaml").read_text()

# The chosen settings and values (PostgreSQL 16 documentation, "Error
# Reporting and Logging"): panic writes no failing statement's text;
# terse leaves out the DETAIL, HINT, QUERY and CONTEXT lines; log keeps
# routine notes but writes no ERROR or WARNING line (FATAL and PANIC stay).
CHOSEN = {"log_min_error_statement": "panic", "log_error_verbosity": "terse", "log_min_messages": "log"}


def services():
    body = COMPOSE.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    parts = re.split(r"^  (\w+):$", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def db_command():
    found = re.findall(r"^    command: (\[.*\])\s*$", services()["db"], re.M)
    assert len(found) == 1, "the db service must carry exactly one command line"
    return re.findall(r'"([^"]*)"', found[0])


def test_db_service_starts_postgres_with_each_chosen_setting_at_its_value():
    command = db_command()
    assert command[0] == "postgres"
    pairs = {}
    for flag, setting in zip(command[1::2], command[2::2]):
        assert flag == "-c", command
        name, _, value = setting.partition("=")
        assert name not in pairs, f"{name} set twice"
        pairs[name] = value
    assert len(command) == 1 + 2 * len(pairs), command
    for name, value in CHOSEN.items():
        assert pairs.get(name) == value, name


def test_db_command_sets_only_the_three_logging_settings():
    # No non-logging parameter and no further log_* parameter; log_min_messages
    # appears once, on the db command line at log, and elsewhere in the file
    # only in the db service's comment block.
    command = db_command()
    names = [s.partition("=")[0] for s in command[2::2]]
    assert sorted(names) == sorted(CHOSEN)
    assert COMPOSE.count("log_min_messages") == 1 + len(
        [l for l in services()["db"].splitlines() if l.lstrip().startswith("#") and "log_min_messages" in l])
    assert [s for s in command if s.startswith("log_min_messages")] == ["log_min_messages=log"]
    assert "ALTER SYSTEM" not in COMPOSE.upper()


def test_the_rest_of_the_compose_file_keeps_its_pins():
    blocks = services()
    assert list(blocks) == ["db", "web", "worker", "caddy"]
    db = blocks["db"]
    assert "    image: postgres:16\n" in db
    assert "    restart: unless-stopped\n" in db
    for name in ("POSTGRES_PASSWORD", "NAKURU_DB_OWNER_PASSWORD", "NAKURU_DB_WEB_PASSWORD",
                 "NAKURU_DB_WORKER_PASSWORD", "NAKURU_LEDGER_OWNER_PASSWORD", "NAKURU_LEDGER_APP_PASSWORD"):
        assert re.search(rf"^      {name}: \$\{{{name}:\?[^}}]*\}}$", db, re.M), name
    assert "      - dbdata:/var/lib/postgresql/data\n" in db
    assert "      - ./initdb:/docker-entrypoint-initdb.d:ro\n" in db
    assert '      test: ["CMD", "pg_isready", "-U", "postgres"]\n      interval: 5s\n      retries: 20\n' in db
    for name, block in blocks.items():
        assert re.findall(r"^    logging:\n      driver: (\S+)$", block, re.M) == ["journald"], name
    assert COMPOSE.count("driver:") == 4
    assert '    command: ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2"]\n' in blocks["web"]
    assert re.search(r"^volumes:\n  dbdata:\n  caddydata:\n  caddyconfig:\n?$", COMPOSE, re.M)
    assert COMPOSE.count("command:") == 3

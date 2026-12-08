"""TASK-011 (T-021) AC1, AC2, AC5: the deploy files send every container's
output to the journal, the host settings (journal limit, daily timer that
rotates before it vacuums, firewall logging off, daily rotation keeping 5)
are installed by setup.sh on a new copy and by a repeatable step on a set-up
copy, and the files that must not change did not. Static checks plus runs of
the host scripts on a made-up host tree with stand-in commands. Made-up data.
"""
import ast
import hashlib
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "deploy" / "server"
HOST = SERVER / "host"
COMPOSE = (SERVER / "compose.yaml").read_text()
WEB_COMMAND = '    command: ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2"]'


def services():
    body = COMPOSE.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    parts = re.split(r"^  (\w+):$", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


# ------------------------------------------------------------------ AC1

def test_all_four_services_use_the_journald_driver_and_no_other_driver():
    blocks = services()
    assert list(blocks) == ["db", "web", "worker", "caddy"]
    for name, block in blocks.items():
        assert re.findall(r"^    logging:\n      driver: (\S+)$", block, re.M) == ["journald"], name
    assert not re.search(r"json-file|driver: local|driver: \"?local", COMPOSE)
    assert COMPOSE.count("driver:") == 4


def test_the_status_folder_is_mounted_read_only_into_the_worker_only():
    mounts = [(n, line.strip()) for n, b in services().items() for line in b.splitlines() if "nakuru-logs" in line]
    assert mounts == [("worker", "- /var/lib/nakuru-logs:/var/lib/nakuru-logs:ro")]
    assert sum("nakuru-logs" in line for line in COMPOSE.splitlines()) == 1
    worker = services()["worker"]
    assert worker.index("command:") < worker.index("    volumes:") < worker.index("    logging:")


def test_the_pins_of_the_existing_deploy_tests_still_hold():
    text = COMPOSE
    assert "image: postgres:16" in text
    assert text.count("ports:") == 1 and '- "80:80"' in text and '- "443:443"' in text
    assert re.search(r"web:\n    <<: \*app\n    environment:\n      NAKURU_PROCESS: web\n", text)
    assert re.search(r"worker:\n    <<: \*app\n    environment:\n      NAKURU_PROCESS: worker\n"
                     r'    command: \["python", "manage.py", "worker"\]', text)
    assert len(re.findall(r"^volumes:$", text, re.M)) == 1 and len(re.findall(r"^services:$", text, re.M)) == 1
    assert re.search(r'^\s+command: (\["gunicorn".*\])\s*$', text, re.M)
    for banned in ("--threads", "--timeout", "GUNICORN_CMD_ARGS"):
        assert banned not in text
    setup = (SERVER / "setup.sh").read_text()
    assert "DJANGO_SETTINGS_MODULE=config.settings.hosted_staging" in setup and "NAKURU_DB_HOST=db" in setup


def test_the_web_command_line_is_the_one_from_the_base_commit():
    assert COMPOSE.splitlines().count(WEB_COMMAND) == 1


# ------------------------------------------------------------------ AC5

BASE_SHA256 = {
    "deploy/server/Caddyfile": "4d0e359a8601bbb719db6eaeca192f15275540e0a8f8c01f5e61a0814fb9d60d",
    "Dockerfile": "4922b33e0bd0d79efcb380764012e78866034663c7607ea496029b9bd56965f7",
    "apps/planner/logs.py": "9ae9148ef1f2fd02facc1f495256d78e3de39eecc5dde6ff635c7d4746ac75c3",
}
BASE_LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django.db.backends": {"level": "WARNING"}},
}


def base_settings_logging_source():
    tree = ast.parse((ROOT / "config/settings/base.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "LOGGING" for t in node.targets):
            return node
    raise AssertionError("LOGGING not found")


def test_files_that_must_not_change_are_byte_identical_to_the_base_commit():
    for path, digest in BASE_SHA256.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path


def test_the_django_logging_value_is_the_base_value():
    assert ast.literal_eval(base_settings_logging_source().value) == BASE_LOGGING


def test_no_access_log_or_client_address_field_in_the_five_places():
    places = {
        "Caddyfile": (SERVER / "Caddyfile").read_text(),
        "Dockerfile": (ROOT / "Dockerfile").read_text(),
        "compose": COMPOSE,
        "planner logs": (ROOT / "apps/planner/logs.py").read_text(),
        "LOGGING": ast.unparse(base_settings_logging_source()),
    }
    pattern = re.compile(r"access[-_ ]?log|X-Forwarded-For|remote_ip|client_ip|REMOTE_ADDR|remote_addr|%\(h\)s|^\s*log\s*(\{|$)",
                         re.I | re.M)
    for name, text in places.items():
        assert not pattern.search(text), name


# ------------------------------------------------------------------ AC2: static

def test_the_journal_setting_keeps_at_most_5_days_in_daily_files():
    conf = (HOST / "nakuru-logs.conf").read_text()
    assert re.search(r"^MaxRetentionSec=5day$", conf, re.M) and re.search(r"^MaxFileSec=1day$", conf, re.M)


def test_the_daily_job_files_order_rotate_then_vacuum_then_status_and_the_timer_is_daily():
    script = (HOST / "log-age.sh").read_text()
    rotate, vacuum = script.index("journalctl --rotate"), script.index("journalctl --vacuum-time=5d")
    assert rotate < vacuum < script.index("oldest_entry_age_seconds=") and script.count("--vacuum") == 1
    assert "ExecStart=/usr/local/lib/nakuru/log-age.sh" in (HOST / "nakuru-log-age.service").read_text()
    timer = (HOST / "nakuru-log-age.timer").read_text()
    assert re.search(r"^OnCalendar=\*-\*-\* \d\d:\d\d:\d\d UTC$", timer, re.M) and "WantedBy=timers.target" in timer


def test_text_logs_rotate_daily_keeping_5_and_only_the_four_logs_are_named():
    conf = (HOST / "nakuru-logs.logrotate").read_text()
    assert re.findall(r"^/var/log/\S+$", conf, re.M) == [
        "/var/log/syslog", "/var/log/kern.log", "/var/log/ufw.log", "/var/log/messages"]
    assert re.search(r"^\tdaily$", conf, re.M) and re.search(r"^\trotate 5$", conf, re.M)


def test_setup_applies_the_host_settings_after_ufw_and_after_its_already_set_up_exit():
    setup = (SERVER / "setup.sh").read_text()
    call = setup.index('bash "$HERE/host/apply-host.sh" settings')
    assert setup.index("already set up") < setup.index("ufw --force enable") < call
    assert "ufw logging off" in (HOST / "apply-host.sh").read_text()


def test_update_reaches_the_repeatable_step_and_all_scripts_are_valid_bash():
    update = (SERVER / "update.sh").read_text()
    assert "host/apply-host.sh\" settings" in update and "host/apply-host.sh\" cleanup" in update
    for script in ("setup.sh", "update.sh", *(f"host/{p.name}" for p in HOST.glob("*.sh"))):
        proc = subprocess.run(["bash", "-n", str(SERVER / script)], capture_output=True, text=True)
        assert proc.returncode == 0, (script, proc.stderr)


# ------------------------------------------------------------------ AC2: runs

def stand_in(bin_dir, name, body):
    path = bin_dir / name
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


RSYSLOG = """/var/log/syslog
{
\trotate 7
\tdaily
\tmissingok
}

/var/log/mail.info
/var/log/mail.log
/var/log/kern.log
/var/log/auth.log
/var/log/messages
{
\trotate 4
\tweekly
\tmissingok
}
"""
UFW = "/var/log/ufw.log\n{\n\trotate 4\n\tweekly\n\tmissingok\n}\n"


def host_tree(tmp_path):
    bin_dir, host = tmp_path / "bin", tmp_path / "host"
    bin_dir.mkdir()
    (host / "etc/logrotate.d").mkdir(parents=True)
    (host / "etc/logrotate.d/rsyslog").write_text(RSYSLOG)
    (host / "etc/logrotate.d/ufw").write_text(UFW)
    calls = tmp_path / "calls.log"
    stand_in(bin_dir, "systemctl", f'echo "systemctl $*" >> {calls}\n')
    stand_in(bin_dir, "ufw", f'echo "ufw $*" >> {calls}\n[ "$1" = status ] && echo "Logging: on (low)"\nexit 0\n')
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "NAKURU_HOST_ROOT": str(host)}
    return host, env, calls


def snapshot(host):
    return {str(p.relative_to(host)): p.read_bytes() for p in sorted(host.rglob("*")) if p.is_file()}


def run(script, env, *args):
    proc = subprocess.run(["bash", str(HOST / script), *args], capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout


def test_the_repeatable_step_installs_the_settings_and_a_second_run_changes_nothing(tmp_path):
    host, env, calls = host_tree(tmp_path)
    run("apply-host.sh", env, "settings")
    first = snapshot(host)
    run("apply-host.sh", env, "settings")
    assert snapshot(host) == first
    assert "MaxRetentionSec=5day" in first["etc/systemd/journald.conf.d/nakuru-logs.conf"].decode()
    assert b"rotate 5" in first["etc/logrotate.d/nakuru-logs"]
    for name in ("log-age.sh", "clean_logs.py"):
        assert first[f"usr/local/lib/nakuru/{name}"] == (HOST / name).read_bytes()
    assert "etc/systemd/system/nakuru-log-age.timer" in first
    log = calls.read_text()
    assert "ufw logging off" in log and "systemctl enable --now nakuru-log-age.timer" in log
    assert first["var/lib/nakuru-host-state/ufw-logging-before"] == b"on (low)\n"  # kept from the first run
    # no other file names the four logs: each is in one logrotate file only
    others = first["etc/logrotate.d/rsyslog"].decode() + first["etc/logrotate.d/ufw"].decode()
    assert not re.search(r"^/var/log/(syslog|kern\.log|ufw\.log|messages)\s*$", others, re.M)
    assert "/var/log/auth.log" in others and "/var/log/mail.log" in others  # other logs keep their settings


def test_the_reverse_step_restores_the_hosts_own_settings(tmp_path):
    host, env, calls = host_tree(tmp_path)
    run("apply-host.sh", env, "settings")
    run("reverse-host.sh", env)
    after = snapshot(host)
    assert after["etc/logrotate.d/rsyslog"].decode() == RSYSLOG and after["etc/logrotate.d/ufw"].decode() == UFW
    assert not [p for p in after if "nakuru-logs" in p and not p.startswith("var/lib/nakuru-logs")]
    assert "etc/systemd/system/nakuru-log-age.timer" not in after
    assert "ufw logging low" in calls.read_text()


def test_the_daily_run_rotates_then_vacuums_then_writes_the_status(tmp_path):
    host, env, calls = host_tree(tmp_path)
    now = 1_800_000_000
    stand_in(tmp_path / "bin", "journalctl",
             f'echo "journalctl $*" >> {calls}\ncase "$*" in *short-unix*) '
             f'printf "{now - 4 * 86400 - 5}.25 host app[1]: made up\\n{now - 60}.5 host app[1]: later\\n";; esac\n')
    status_dir = tmp_path / "status"
    env.update(NAKURU_STATUS_DIR=str(status_dir), NAKURU_NOW_EPOCH=str(now))
    run("log-age.sh", env)
    ordered = [line for line in calls.read_text().splitlines() if line.startswith("journalctl")]
    assert ordered[0] == "journalctl --rotate" and ordered[1] == "journalctl --vacuum-time=5d"
    assert (status_dir / "status").read_text() == (
        f"oldest_entry_age_seconds={4 * 86400 + 5}\nrun_at=2027-01-15T08:00:00Z\n")
    assert oct((status_dir / "status").stat().st_mode & 0o777) == "0o644"


# ------------------------------------------------------------------ other logrotate files

FORMS = {
    "one-line": "/var/log/syslog {\n\trotate 7\n\tpostrotate\n\t\techo /var/log/syslog\n\tendscript\n}\n",
    "several-on-a-line": '# /var/log/syslog stays in this comment\n/var/log/mail.log /var/log/kern.log "/var/log/messages" {\n\tweekly\n}\n',
    "continued": "/var/log/auth.log \\\n/var/log/ufw.log \\\n/var/log/cron.log\n{\n\tweekly\n}\n",
    "other-logs-only": "/var/log/auth.log {\n\tweekly\n}\n",
}
NAMED = re.compile(r"(?<![\w-])/var/log/(syslog|kern\.log|ufw\.log|messages)(?![\w.-])")


def test_every_form_of_naming_the_four_logs_is_rewritten_and_nothing_is_left_twice(tmp_path):
    host, env, calls = host_tree(tmp_path)
    for name, text in FORMS.items():
        (host / "etc/logrotate.d" / name).write_text(text)
    run("apply-host.sh", env, "settings")
    first = snapshot(host)
    for name, text in FORMS.items():
        body = first[f"etc/logrotate.d/{name}"].decode()
        header = "".join(line for line in body.splitlines(keepends=True) if not line.startswith(("\t", "#")))
        assert not NAMED.search(header), name  # no header names one of the four
        if name != "other-logs-only":
            assert first[f"var/lib/nakuru-host-state/logrotate-original/{name}"].decode() == text
    assert first["etc/logrotate.d/other-logs-only"].decode() == FORMS["other-logs-only"]  # untouched
    assert "echo /var/log/syslog" in first["etc/logrotate.d/one-line"].decode()  # script bodies are not headers
    assert "# /var/log/syslog stays" in first["etc/logrotate.d/several-on-a-line"].decode()
    assert "/var/log/mail.log" in first["etc/logrotate.d/several-on-a-line"].decode()
    run("apply-host.sh", env, "settings")
    assert snapshot(host) == first
    run("reverse-host.sh", env)
    for name, text in FORMS.items():
        assert (host / "etc/logrotate.d" / name).read_text() == text


def test_a_wildcard_that_still_matches_a_log_stops_the_step_and_changes_that_file_not_at_all(tmp_path):
    host, env, calls = host_tree(tmp_path)
    wild = "/var/log/*.log {\n\tweekly\n}\n"
    (host / "etc/logrotate.d/wild").write_text(wild)
    proc = subprocess.run(["bash", str(HOST / "apply-host.sh"), "settings"], capture_output=True, text=True, env=env)
    assert proc.returncode == 1 and "cannot rewrite" in proc.stdout.lower() and "wild" in proc.stdout
    assert (host / "etc/logrotate.d/wild").read_text() == wild
    assert not (host / "etc/logrotate.d/nakuru-logs").exists()  # never installed beside a duplicate


def test_the_journal_has_no_size_cap_by_decision_and_the_oldest_entry_is_read_without_walking_the_journal(tmp_path):
    assert "SystemMaxUse" not in (HOST / "nakuru-logs.conf").read_text()
    host, env, calls = host_tree(tmp_path)
    now = 1_800_000_000
    done = tmp_path / "walked-everything"
    stand_in(tmp_path / "bin", "journalctl",
             f'case "$*" in *short-unix*) echo "{now - 86400}.5 host app[1]: first"; '
             f'i=0; while [ $i -lt 100000 ]; do echo "{now}.0 host app[1]: later"; i=$((i+1)); done; touch {done};; esac\n')
    env.update(NAKURU_STATUS_DIR=str(tmp_path / "status"), NAKURU_NOW_EPOCH=str(now))
    run("log-age.sh", env)
    assert (tmp_path / "status/status").read_text().startswith("oldest_entry_age_seconds=86400\n")
    assert not done.exists()  # the reader stopped after the first line


def test_the_check_never_prints_a_negative_age(tmp_path):
    host, env, calls = host_tree(tmp_path)
    now = 1_800_000_000
    status = tmp_path / "status"
    status.mkdir()
    (status / "status").write_text("oldest_entry_age_seconds=5\nrun_at=2027-01-16T08:00:00Z\n")  # a day ahead of now
    stand_in(tmp_path / "bin", "journalctl", f'echo "{now + 500}.0 host app[1]: ahead"\n')
    stand_in(tmp_path / "bin", "docker", "exit 0\n")
    env.update(NAKURU_STATUS_DIR=str(status), NAKURU_NOW_EPOCH=str(now))
    out = run("check-logs.sh", env)
    assert "-" not in re.sub(r"[A-Za-z]+-[A-Za-z]+", "", out.split("Log driver")[0])
    assert "Daily run: last ran 0 days 0 hours ago." in out


# ------------------------------------------------------------------ T-023: su line for forced rotation

def stanza_directives(conf):
    return [line.strip() for line in conf.split("\n{\n", 1)[1].split("\n}", 1)[0].splitlines()
            if line.startswith("\t") and not line.startswith("\t\t")]


def test_the_stanza_has_one_su_directive_naming_root_and_syslog():
    directives = stanza_directives((HOST / "nakuru-logs.logrotate").read_text())
    assert [d for d in directives if d.split()[0] == "su"] == ["su root syslog"]
    for kept in ("daily", "rotate 5", "missingok", "notifempty", "compress", "delaycompress", "sharedscripts"):
        assert kept in directives


def installed_logrotate(tmp_path, group_present):
    host, env, calls = host_tree(tmp_path)
    stand_in(tmp_path / "bin", "getent",
             "exit 0\n" if group_present else "exit 2\n")
    run("apply-host.sh", env, "settings")
    return host, env, (host / "etc/logrotate.d/nakuru-logs").read_text()


def test_the_su_line_is_installed_when_the_host_has_a_syslog_group(tmp_path):
    host, env, text = installed_logrotate(tmp_path, True)
    assert text == (HOST / "nakuru-logs.logrotate").read_text()
    assert "\tsu root syslog\n" in text


def test_the_su_line_is_left_out_when_the_host_has_no_syslog_group(tmp_path):
    host, env, text = installed_logrotate(tmp_path, False)
    source = (HOST / "nakuru-logs.logrotate").read_text()
    assert "su " not in text
    assert text == source.replace("\tsu root syslog\n", "")
    run("apply-host.sh", env, "settings")  # a repeat run keeps the same result
    assert (host / "etc/logrotate.d/nakuru-logs").read_text() == text


PRE_FIX_STANZA = """/var/log/syslog
/var/log/kern.log
/var/log/ufw.log
/var/log/messages
{
\tdaily
\trotate 5
\tmissingok
\tnotifempty
\tcompress
\tdelaycompress
\tsharedscripts
\tpostrotate
\t\tsystemctl kill --signal=HUP rsyslog.service >/dev/null 2>&1 || true
\tendscript
}
"""


def test_logrotate_refuses_the_old_stanza_and_accepts_the_fixed_one_in_an_unsafe_folder(tmp_path):
    """Proves the T-023 defect and fix with the real logrotate: run as root, a log
    folder that is group-writable by a non-root group makes logrotate skip a stanza
    with no su line (old file) but not one with su naming root and the folder's group."""
    import grp
    import shutil
    if shutil.which("logrotate") is None:
        pytest.skip("no logrotate program on the PATH")
    if os.geteuid() != 0:
        pytest.skip("logrotate checks the folder only when run as root")
    logdir = tmp_path / "log"
    logdir.mkdir()
    os.chown(logdir, -1, 1)  # a non-zero group
    os.chmod(logdir, 0o775)
    group = grp.getgrgid(1).gr_name
    names = ("syslog", "kern.log", "ufw.log", "messages")
    fixed = (HOST / "nakuru-logs.logrotate").read_text().replace("su root syslog", f"su root {group}")
    assert f"su root {group}" in fixed and "su " not in PRE_FIX_STANZA

    def debug(name, body):
        for log in names:
            (logdir / log).write_text("line\n")
            body = body.replace(f"/var/log/{log}\n", f"{logdir}/{log}\n")
        conf = tmp_path / name
        conf.write_text(body)
        conf.chmod(0o644)
        proc = subprocess.run(["logrotate", "--debug", "--state", str(tmp_path / (name + ".state")), str(conf)],
                              capture_output=True, text=True)
        return proc.stdout + proc.stderr

    refused = debug("old", PRE_FIX_STANZA)
    assert re.search(r"insecure permissions", refused, re.I), refused
    accepted = debug("fixed", fixed)
    for log in names:
        assert f"{logdir}/{log}" in accepted, accepted
    assert not re.search(r"skipping|insecure|unknown group", accepted, re.I), accepted


def test_no_test_name_is_used_twice_in_the_same_log_test_file():
    here = Path(__file__).resolve().parent
    for name in ("test_log_limits_deploy.py", "test_log_cleanup.py", "test_log_age_job.py"):
        tree = ast.parse((here / name).read_text())
        names = [n.name for n in ast.walk(tree)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")]
        repeated = sorted({n for n in names if names.count(n) > 1})
        assert not repeated, f"{name} repeats test names: {repeated}"

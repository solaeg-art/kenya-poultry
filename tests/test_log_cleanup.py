"""TASK-011 (T-021) AC3: the repeatable step's one-time clean-up, run on a
made-up host tree. Rotated copies of syslog, kern.log, ufw.log and messages
that hold a line over 5 days old go, whole; younger copies and the active
files stay; every other /var/log file stays byte for byte; exactly the exited
containers of the stand-in list are removed; a second run changes nothing;
lines without a year are dated correctly across New Year. Made-up lines only.
"""
import datetime as dt
import gzip
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "deploy" / "server" / "host" / "clean_logs.py"
NOW = dt.datetime(2026, 12, 10, 12, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=3)))
DAY = dt.timedelta(days=1)


def traditional(when):
    return f"{when:%b} {when.day:>2} {when:%H:%M:%S} host kernel: made-up line {when:%d%H}\n"


def iso(when):
    return f"{when.isoformat(timespec='microseconds')} host kernel: made-up line {when:%d%H}\n"


def write(path, lines, gz=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(lines).encode()
    path.write_bytes(gzip.compress(data) if gz else data)


def build(root, now=NOW, fmt=traditional):
    """(i) active files up to 1 day old; rotated copies of 3, 6 and 20 days.
    (ii) other logs 20 days old."""
    log = root / "var/log"
    for name, f in (("syslog", fmt), ("kern.log", fmt), ("ufw.log", iso)):
        write(log / name, [f(now - dt.timedelta(hours=h)) for h in (24, 12, 1)])
        write(log / f"{name}.1", [f(now - 3 * DAY)] * 3)
        write(log / f"{name}.2.gz", [f(now - 6 * DAY)] * 3, gz=True)
        write(log / f"{name}.3.gz", [f(now - 20 * DAY)] * 3, gz=True)
    for name in ("auth.log", "dpkg.log", "cloud-init.log", "auth.log.2.gz"):
        write(log / name, [traditional(now - 20 * DAY)] * 2, gz=name.endswith(".gz"))


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def stand_ins(tmp_path, states):
    listing = tmp_path / "containers.txt"
    listing.write_text("".join(f"{cid} {state}\n" for cid, state in states))
    removed = tmp_path / "removed.txt"
    docker = tmp_path / "docker"
    docker.write_text(f'#!/bin/sh\necho "$@" >> {tmp_path}/docker-args.txt\nif [ "$1" = rm ]; then shift 1; for id in "$@"; do echo "$id" >> {removed}; '
                      f'grep -v "^$id " {listing} > {listing}.new; mv {listing}.new {listing}; done; fi\n')
    docker.chmod(0o755)
    rotate = tmp_path / "rotate"
    rotate.write_text("#!/bin/sh\nfor n in syslog kern.log ufw.log messages; do f=\"$1/var/log/$n\"; [ -f \"$f\" ] || continue; "
                      "for i in 3 2 1; do [ -f \"$f.$i\" ] && mv \"$f.$i\" \"$f.$((i+1))\"; done; mv \"$f\" \"$f.1\"; : > \"$f\"; done\n")
    rotate.chmod(0o755)
    called = tmp_path / "rotated.txt"
    return listing, removed, docker, rotate, called


def clean(root, tmp_path, listing, docker, rotate, now=NOW, command="clean"):
    env = {**os.environ, "NAKURU_NOW": now.isoformat(), "NAKURU_DOCKER": str(docker),
           "NAKURU_CONTAINER_LIST": str(listing), "NAKURU_ROTATE_CMD": f"{rotate} {root}"}
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), "--root", str(root), command],
                          capture_output=True, text=True, env=env)
    return proc


STATES = [("c1", "running"), ("c2", "exited"), ("c3", "running"), ("c4", "running"), ("c5", "exited"), ("c6", "running"),
          ("c7", "created"), ("c8", "dead"), ("c9", "paused"), ("c10", "restarting")]


def test_cleanup_deletes_only_what_is_over_the_limit_and_a_second_run_changes_nothing(tmp_path):
    root = tmp_path / "host"
    build(root)
    before = snapshot(root)
    listing, removed, docker, rotate, called = stand_ins(tmp_path, STATES)
    proc = clean(root, tmp_path, listing, docker, rotate)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    after = snapshot(root)
    gone = sorted(set(before) - set(after))
    assert gone == sorted(f"var/log/{n}.{s}" for n in ("kern.log", "syslog", "ufw.log") for s in ("2.gz", "3.gz"))
    for path, data in before.items():  # everything else, active files and 3-day copies included, byte for byte
        if path in after:
            assert after[path] == data, path
    assert removed.read_text().split() == ["c2", "c5"]  # only the exited ones: not created, dead or running
    assert (tmp_path / "docker-args.txt").read_text().splitlines()[-1] == "rm c2 c5"  # never -v: no volume is removed
    assert "-v" not in (tmp_path / "docker-args.txt").read_text()
    assert "made-up" not in proc.stdout  # prints counts, never a log line
    again = clean(root, tmp_path, listing, docker, rotate)
    assert again.returncode == 0 and snapshot(root) == after and removed.read_text().split() == ["c2", "c5"]


def test_nothing_old_means_nothing_changes(tmp_path):
    root = tmp_path / "host"
    log = root / "var/log"
    write(log / "syslog", [traditional(NOW - 3600 * h * dt.timedelta(seconds=1)) for h in (20, 2)])
    write(log / "syslog.1", [traditional(NOW - 2 * DAY)])
    write(log / "auth.log", [traditional(NOW - 20 * DAY)])
    before = snapshot(root)
    listing, removed, docker, rotate, called = stand_ins(tmp_path, [(f"c{i}", "running") for i in range(4)])
    assert clean(root, tmp_path, listing, docker, rotate).returncode == 0
    assert snapshot(root) == before and not removed.exists()


def test_a_log_within_its_limit_is_never_rotated_by_the_cleanup_however_often_it_runs(tmp_path):
    root = tmp_path / "host"
    log = root / "var/log"
    write(log / "syslog", [traditional(NOW - 5 * DAY + dt.timedelta(minutes=1)), traditional(NOW - 2 * DAY)])
    write(log / "kern.log", [traditional(NOW - 3 * DAY)])
    write(log / "ufw.log.1", [traditional(NOW - 4 * DAY)])
    before = snapshot(root)
    listing, removed, docker, rotate, called = stand_ins(tmp_path, [])
    rotate.write_text(f"#!/bin/sh\necho rotated >> {called}\n")
    for _ in range(3):  # for example every update.sh run
        assert clean(root, tmp_path, listing, docker, rotate).returncode == 0
    assert not called.exists() and snapshot(root) == before


def test_an_active_file_that_still_holds_old_lines_is_rotated_first_and_not_lost(tmp_path):
    root = tmp_path / "host"
    log = root / "var/log"
    write(log / "syslog", [traditional(NOW - 8 * DAY), traditional(NOW - 2 * DAY), traditional(NOW - 3600 * dt.timedelta(seconds=1))])
    write(log / "kern.log", [traditional(NOW - 3 * 3600 * dt.timedelta(seconds=1))])
    listing, removed, docker, rotate, called = stand_ins(tmp_path, STATES)
    proc = clean(root, tmp_path, listing, docker, rotate)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    after = snapshot(root)
    # the rotation moved the active files whole into copies; the syslog copy held an 8-day line and went, whole
    assert "var/log/syslog.1" not in after and after["var/log/syslog"] == b""
    assert after["var/log/kern.log.1"].count(b"\n") == 1
    again = clean(root, tmp_path, listing, docker, rotate)
    assert again.returncode == 0 and snapshot(root) == after


def test_lines_without_a_year_are_dated_correctly_across_new_year(tmp_path):
    now = dt.datetime(2027, 1, 3, 12, 0, 0, tzinfo=NOW.tzinfo)
    root = tmp_path / "host"
    log = root / "var/log"
    write(log / "syslog", [traditional(now - dt.timedelta(hours=2))])
    write(log / "syslog.1", [traditional(dt.datetime(2026, 12, 30, 12, 0, 0, tzinfo=NOW.tzinfo))])  # 4 days old
    write(log / "syslog.2.gz", [traditional(dt.datetime(2026, 12, 20, 12, 0, 0, tzinfo=NOW.tzinfo))], gz=True)  # 14 days
    write(log / "kern.log.1", [traditional(dt.datetime(2026, 12, 28, 11, 0, 0, tzinfo=NOW.tzinfo))])  # 6 days 1 hour
    write(log / "kern.log.2", [traditional(dt.datetime(2026, 12, 29, 13, 0, 0, tzinfo=NOW.tzinfo))])  # 4 days 23 hours
    for path in log.iterdir():  # the file's modification time must not decide the year
        os.utime(path, (now.timestamp(), now.timestamp()))
    listing, removed, docker, rotate, called = stand_ins(tmp_path, [])
    assert clean(root, tmp_path, listing, docker, rotate, now=now).returncode == 0
    assert sorted(p.name for p in log.iterdir()) == ["kern.log.2", "syslog", "syslog.1"]


def test_leap_day_lines_and_an_unreadable_year_do_not_crash(tmp_path):
    now = dt.datetime(2028, 3, 2, 12, 0, 0, tzinfo=NOW.tzinfo)
    root = tmp_path / "host"
    write(root / "var/log/syslog.1", ["Feb 29 10:00:00 host x: made-up\n", "not a dated line\n"])
    listing, removed, docker, rotate, called = stand_ins(tmp_path, [])
    assert clean(root, tmp_path, listing, docker, rotate, now=now).returncode == 0
    assert (root / "var/log/syslog.1").exists()  # 2 days old


def test_trim_and_report_never_rotate_or_touch_containers(tmp_path):
    root = tmp_path / "host"
    build(root)
    listing, removed, docker, rotate, called = stand_ins(tmp_path, STATES)
    proc = clean(root, tmp_path, listing, docker, rotate, command="trim")
    assert proc.returncode == 0 and not removed.exists()
    assert not (root / "var/log/syslog.2.gz").exists() and (root / "var/log/syslog.1").exists()
    report = clean(root, tmp_path, listing, docker, rotate, command="report")
    assert report.stdout.strip() == "Text logs: the oldest entry is 3 days 0 hours old."

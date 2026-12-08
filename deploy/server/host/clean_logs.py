#!/usr/bin/env python3
"""Keeps the host's address-bearing text logs and the exited containers of
this copy within the 5-day limit (ADR-005, CON-006). Standard library only.

    clean_logs.py [--root DIR] trim     delete rotated copies that hold a line over 5 days old
    clean_logs.py [--root DIR] clean    the one-time clean-up: rotate a log that still holds
                                        lines over 5 days old, then trim, then remove the
                                        exited containers of this copy
    clean_logs.py [--root DIR] report   print how old the oldest line is

A log within its limit is never rotated by this script, so running it again
(every update does) changes nothing. Containers are removed with a plain
"docker rm" (state exited only, never with -v): no volume is ever removed.

It reads and deletes only inside store (c): syslog, kern.log, ufw.log and
messages under DIR/var/log, with their rotated and compressed copies, and
(clean only) the exited containers of the compose project. Every other file
is left alone. A rotated copy is deleted whole if any line in it is older
than 5 days. It prints counts and file names only, never a line.

Test hooks: NAKURU_NOW (ISO time), NAKURU_ROTATE_CMD, NAKURU_DOCKER,
NAKURU_CONTAINER_LIST (a file of "id state" lines instead of docker ps).
"""
import argparse
import bz2
import datetime as dt
import gzip
import lzma
import os
import re
import shlex
import subprocess
import sys

PROJECT = "nakuru-test"
LOG_NAMES = ("syslog", "kern.log", "ufw.log", "messages")
KEEP = dt.timedelta(days=5)
REMOVABLE_STATES = ("exited",)
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
TRADITIONAL = re.compile(r"^([A-Z][a-z]{2}) +(\d{1,2}) (\d{2}):(\d{2}):(\d{2})")
ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:[.,]\d+)?(Z|[+-]\d{2}:?\d{2})?")
OPENERS = {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open}


def get_now():
    text = os.environ.get("NAKURU_NOW")
    if text:
        value = dt.datetime.fromisoformat(text)
        return value if value.tzinfo else value.astimezone()
    return dt.datetime.now().astimezone()


def line_time(line, now):
    """The time at the start of a log line, or None. Lines without a year
    ("Dec 30 ...") take the latest year that does not put them in the future,
    so December lines read in January are December of the year before."""
    m = ISO.match(line)
    if m:
        y, mo, d, h, mi, s, zone = m.groups()
        tz = now.tzinfo
        if zone:
            if zone == "Z":
                tz = dt.timezone.utc
            else:
                sign = -1 if zone[0] == "-" else 1
                digits = zone[1:].replace(":", "")
                tz = dt.timezone(sign * dt.timedelta(hours=int(digits[:2]), minutes=int(digits[2:])))
        try:
            return dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(s), tzinfo=tz)
        except ValueError:
            return None
    m = TRADITIONAL.match(line)
    if m and m.group(1) in MONTHS:
        mon, day, h, mi, s = MONTHS[m.group(1)], int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
        for year in (now.year, now.year - 1, now.year - 2, now.year - 3, now.year - 4):
            try:
                t = dt.datetime(year, mon, day, h, mi, s, tzinfo=now.tzinfo)
            except ValueError:  # 29 February in a year without one
                continue
            if t <= now + dt.timedelta(days=1):
                return t
    return None


def oldest_line(path, now):
    """(oldest dated line's time or None, whether the file was readable to its end)."""
    opener = OPENERS.get(os.path.splitext(path)[1], open)
    oldest = None
    complete = True
    try:
        with opener(path, "rt", errors="replace") as handle:
            for line in handle:
                t = line_time(line, now)
                if t is not None and (oldest is None or t < oldest):
                    oldest = t
    except (OSError, EOFError):
        complete = False  # a copy cut short by a crash: use what was read
    return oldest, complete


def is_older(path, now, limit):
    oldest, _ = oldest_line(path, now)
    if oldest is None:
        oldest = dt.datetime.fromtimestamp(os.path.getmtime(path), tz=now.tzinfo)
    return oldest < now - limit


def stores(root):
    """[(active path, [rotated copies])] for the four logs that exist."""
    logdir = os.path.join(root, "var", "log")
    found = []
    for name in LOG_NAMES:
        rotated = re.compile(r"^%s(\.\d+|-\d{8})(\.gz|\.bz2|\.xz)?$" % re.escape(name))
        copies = sorted(os.path.join(logdir, f) for f in (os.listdir(logdir) if os.path.isdir(logdir) else [])
                        if rotated.match(f))
        active = os.path.join(logdir, name)
        if os.path.isfile(active) or copies:
            found.append((active, copies))
    return found


def trim(root, now):
    removed = 0
    for _active, copies in stores(root):
        for path in copies:
            if os.path.isfile(path) and is_older(path, now, KEEP):
                os.unlink(path)
                removed += 1
    print("Removed %d rotated text-log copies holding lines over 5 days old." % removed)
    return removed


def rotate_if_needed(root, now):
    needed = []
    for active, _copies in stores(root):
        oldest = oldest_line(active, now)[0] if os.path.isfile(active) else None
        if oldest is not None and oldest < now - KEEP:
            needed.append(active)
    if not needed:
        return False
    default = "logrotate --force %s" % os.path.join(root, "etc", "logrotate.d", "nakuru-logs")
    subprocess.run(shlex.split(os.environ.get("NAKURU_ROTATE_CMD", default)), check=True)
    print("Rotated the text logs once (a file held lines over 5 days old).")
    return True


def containers():
    listing = os.environ.get("NAKURU_CONTAINER_LIST")
    if listing:
        with open(listing) as handle:
            return [line.split()[:2] for line in handle if len(line.split()) >= 2]
    out = subprocess.run(
        shlex.split(os.environ.get("NAKURU_DOCKER", "docker"))
        + ["ps", "-a", "--filter", "label=com.docker.compose.project=" + PROJECT, "--format", "{{.ID}} {{.State}}"],
        check=True, capture_output=True, text=True).stdout
    return [line.split()[:2] for line in out.splitlines() if len(line.split()) >= 2]


def remove_exited():
    ids = [cid for cid, state in containers() if state in REMOVABLE_STATES]
    if ids:
        subprocess.run(shlex.split(os.environ.get("NAKURU_DOCKER", "docker")) + ["rm"] + ids,
                       check=True, capture_output=True)
    print("Removed %d exited containers of this copy." % len(ids))
    return len(ids)


def human(delta):
    seconds = max(0, int(delta.total_seconds()))
    return "%d days %d hours" % (seconds // 86400, seconds % 86400 // 3600)


def report(root, now):
    oldest = None
    for active, copies in stores(root):
        for path in [active] + copies:
            if os.path.isfile(path):
                t, _ = oldest_line(path, now)
                if t is not None and (oldest is None or t < oldest):
                    oldest = t
    if oldest is None:
        print("Text logs: no dated lines found.")
    else:
        print("Text logs: the oldest entry is %s old." % human(now - oldest))


OURS = ("/var/log/syslog", "/var/log/kern.log", "/var/log/ufw.log", "/var/log/messages")
IGNORED_SUFFIXES = (".dpkg-old", ".dpkg-dist", ".dpkg-new", ".rpmsave", ".rpmorig", ".rpmnew", ".swp",
                    ".cfsaved", ".disabled", "~")
PATH_WORD = re.compile(r'(?<![^\s"\'])(["\']?)(/var/log/(?:syslog|kern\.log|ufw\.log|messages))\1(?![^\s"\'\\{])')


def header_parts(text):
    """[(is_header, line)]: a line (or the part of it before "{") outside every
    stanza body is a header and names logs; comment lines never do."""
    depth, out = 0, []
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("#"):
            out.append((False, line))
            continue
        if depth == 0:
            head, brace, rest = line.partition("{")
            out.append((True, head))
            if brace:
                out.append((False, brace + rest))
        else:
            out.append((False, line))
        depth += line.count("{") - line.count("}")
    return out


def unlist(path, backup_dir):
    """Point the four logs' entries in another logrotate file at a name that
    never exists (so only nakuru-logs names them). Returns 0 when nothing was
    needed or the rewrite is complete; 3, with the file untouched, when a log
    is still named afterwards (for example through a wildcard)."""
    if os.path.basename(path).endswith(IGNORED_SUFFIXES):
        return 0
    with open(path, encoding="utf-8", errors="surrogateescape") as handle:
        text = handle.read()
    parts = header_parts(text)
    new = "".join(PATH_WORD.sub(lambda m: m.group(1) + "/var/log/nakuru-moved-" + m.group(2)[9:] + m.group(1), line)
                  if header else line for header, line in parts)
    import fnmatch
    for header, line in header_parts(new):
        if not header:
            continue
        for word in line.replace("\\", " ").split():
            word = word.strip("\"'")
            if word.startswith("/") and any(fnmatch.fnmatchcase(o, word) for o in OURS):
                print("Cannot rewrite %s: it still names %s. Nothing in it was changed." % (path, word))
                return 3
    if new != text:
        os.makedirs(backup_dir, exist_ok=True)
        saved = os.path.join(backup_dir, os.path.basename(path))
        if not os.path.exists(saved):
            with open(saved, "w", encoding="utf-8", errors="surrogateescape") as handle:
                handle.write(text)
        with open(path, "w", encoding="utf-8", errors="surrogateescape") as handle:
            handle.write(new)
        print("Rewrote the entries for the four logs in %s." % path)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default="/")
    parser.add_argument("command", choices=("trim", "clean", "report", "unlist"))
    parser.add_argument("files", nargs="*", help="unlist: logrotate files, then the backup folder last")
    args = parser.parse_args(argv)
    if args.command == "unlist":
        *files, backup_dir = args.files
        return max([unlist(f, backup_dir) for f in files] + [0])
    root, now = args.root, get_now()
    if args.command == "report":
        report(root, now)
        return 0
    if args.command == "trim":
        trim(root, now)
        return 0
    rotate_if_needed(root, now)
    trim(root, now)
    remove_exited()
    left = [a for a, _ in stores(root) if os.path.isfile(a) and is_older(a, now, KEEP)]
    if left:
        print("Still holding lines over 5 days old (not rotated): " + ", ".join(os.path.basename(a) for a in left))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

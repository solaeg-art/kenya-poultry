"""TASK-052 AC6 (VER-201, gunicorn part): open, mistype and delete made-up picture addresses, force an error on
them, with the switch on and off, and search everything gunicorn and Django wrote for the keys, the token and
made-up markers. Writes gunicorn_log_result.txt. Run from the repository root:

    NAKURU_ENV_FILE=... python docs/evidence/TASK-052/gunicorn_log_run.py"""
import os
import secrets
import socket
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import run_common as run

work = Path(tempfile.mkdtemp())
os.environ["TASK052_FAULT"] = str(work / "fault")
run.setup()

from apps.planner import picture_loop  # noqa: E402

lines, written, secrets_used = [], b"", []
for switch in ("on", "off"):
    os.environ["NAKURU_PLANNER_PUBLIC"] = "on"
    server, base = run.serve(work / "on.log", "gunicorn_app:application")
    picture_loop.ensure()
    time.sleep(1)
    token = run.make_plan(base, "en")
    page = run.fetch(base, "/planner/en/confirm/", {"form_token": token})[2].decode()
    addresses = run.pictures_in(page)
    assert len(addresses) == 3, "the pictures were not made"
    picture_loop.stop()
    if switch == "off":
        server.terminate()
        server.wait(10)
        written += (work / "on.log").read_bytes()
        os.environ["NAKURU_PLANNER_PUBLIC"] = "off"
        server, base = run.serve(work / "off.log", "gunicorn_app:application")
    keys = [a.split("/")[3] for a in addresses]
    markers = ["MADEUPMARK" + secrets.token_hex(16), secrets.token_hex(16)]
    secrets_used += keys + markers + [token]
    statuses = [run.fetch(base, path)[0] for path in addresses + [
        f"/planner/pic/{markers[0]}/", f"/planner/pic/{markers[1]}/", f"/planner/pic/{keys[0]}x/{markers[0]}",
        f"/planner/pics/{keys[1]}/{markers[0]}"]]
    (work / "fault").write_text(f"{markers[0]} {token}")
    statuses += [run.fetch(base, addresses[0])[0], run.fetch(base, f"/planner/pic/{markers[1]}/")[0]]
    (work / "fault").unlink()
    # a request line gunicorn itself refuses (too long), and one with a bad version
    host, port = urlsplit(base).hostname, urlsplit(base).port
    for line in (f"GET /planner/pic/{keys[2]}/{markers[0]}{'a' * 9000} HTTP/1.1",
                 f"GET /planner/pic/{keys[2]}/{markers[0]} HTTQ/9"):
        with socket.create_connection((host, port), timeout=10) as raw:
            raw.sendall(f"{line}\r\nHost: localhost\r\n\r\n".encode())
            lines.append(f"switch {switch}: refused request line answered {raw.recv(20)!r}")
    run.fetch(base, "/planner/en/delete/confirm/", {"form_token": token})
    statuses += [run.fetch(base, a)[0] for a in addresses]
    lines.append(f"switch {switch}: {len(statuses)} picture requests, statuses {sorted(set(statuses))}")
    time.sleep(1)
    server.terminate()
    server.wait(10)
    written += (work / ("on.log" if switch == "on" else "off.log")).read_bytes()

found = [s for s in secrets_used if s.encode() in written]
lines.append(f"captured gunicorn and Django output: {len(written)} bytes, {len(written.splitlines())} lines")
lines.append(f"forced-error records in it: {written.count(b'error class RuntimeError')}")
lines.append(f"searched {len(secrets_used)} keys, markers and tokens: {len(found)} found")
(run.HERE / "gunicorn_log_result.txt").write_text("\n".join(lines) + "\n")
(run.HERE / "gunicorn_log_captured.txt").write_bytes(written.replace(str(run.ROOT).encode(), b"<repo>"))
print("\n".join(lines))
raise SystemExit(1 if found else 0)

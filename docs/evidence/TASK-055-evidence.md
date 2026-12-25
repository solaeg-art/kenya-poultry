# TASK-055 evidence: the front door keeps no request in its log while the website is stopped

Base-sha 139123d16b7a89650120e90c98e5e99a7d9d861d. Run on 2026-12-25 on the implementer's cloud machine
(local compose copy, made-up data, loopback requests only). Nothing here touched the hosted copy.
Only logger names, levels and counts are taken from Caddy's output; no log line, address or marker is copied.

## Command for sitting B (read this first)

`update.sh` alone does **not** make Caddy read the new Caddyfile. After `update.sh`, from the repository folder:

```
docker compose --project-directory deploy/server up -d --force-recreate --no-deps caddy
```

## Diffs against Base-sha

`git diff 139123d -- deploy/server/Caddyfile` (3 added lines, no comment line, 0 other changes):

```diff
@@ -3,6 +3,9 @@
 # CADDY_GLOBAL stays empty on a real server; tests set it to local_certs.
 {
 	{$CADDY_GLOBAL}
+	log default {
+		exclude http.log.error http.handlers
+	}
 }
 
 {$SITE_ADDRESS} {
```

`git diff 139123d -- tests/test_log_limits_deploy.py` (1 value):

```diff
-    "deploy/server/Caddyfile": "4d0e359a8601bbb719db6eaeca192f15275540e0a8f8c01f5e61a0814fb9d60d",
+    "deploy/server/Caddyfile": "257fa5ddcd299c2833c6e324b3d72502d5e4b608cf4a500e32d6ddbf4bfb0220",
```

sha256 of the changed Caddyfile: `257fa5ddcd299c2833c6e324b3d72502d5e4b608cf4a500e32d6ddbf4bfb0220`.
No other file under `deploy/` changed.

## Caddy version and configuration

- Image `caddy:2` (local, unchanged). `caddy version`: `v2.11.9 h1:bhZtcRKQOq0fuLvEgCdPYvUxXyGn9kzjG4lh2332DTE=`.
- `caddy adapt` of the changed Caddyfile, logging part:
  `{"logs": {"default": {"exclude": ["http.log.error", "http.handlers"]}}}`

## Method

- Docker 29.9.3. `dockerd` and `/usr/lib/systemd/systemd-journald` were both installed but not running and were
  started by hand (the journald log driver failed with "journald is not enabled on this host" before that).
- Copy: a local clone at 139123d whose upstream was another local clone; the task head was a throwaway commit
  there (the two changed files). No commit or push in the project repository.
- The platform's own `setup.sh`, `compose.yaml` and `update.sh`, unchanged, with `SKIP_SYSTEM=1 SKIP_BUILD=1
  SKIP_HOST=1`, `CADDY_GLOBAL=local_certs`, a made-up site address resolved to 127.0.0.1, the local images
  `nakuru-platform:local` and `postgres:16`, planner on (its default off production), empty volumes, torn down after.
- HTTPS was verified against the copy's own local root certificate.
- Stopped-web check: `docker compose stop web`; one plan-link address (marker P) and one picture address
  (marker K), 32 random hex characters each, fresh for every run; Caddy's journal entries for that window
  counted; web started again.

## Local run (AC3, AC4)

Stopped-web checks, in the order run:

| Caddy running | Status P / K | Lines with marker P / K | `http.log.error` or `http.handlers.*` lines | Lines with a request object | All lines in window, by logger |
| --- | --- | --- | --- | --- | --- |
| Base-sha Caddyfile | 502 / 502 | 1 / 1 | 2 | 2 | 2: `http.log.error` error 2 |
| After `update.sh` only | 502 / 502 | 1 / 1 | 2 | 2 | 2: `http.log.error` error 2 |
| After the caddy recreate (task head) | 502 / 502 | 0 / 0 | 0 | 0 | 0 |

Web up, through the front door (`/planner/en/`, `/planner/sw/`, one made-up picture address): 200, 200, 200 both
on the Base-sha copy and on the task head after the recreate.

Start and certificate lines (message counts):

| Run | `server running` | `serving initial configuration` | `enabling automatic TLS certificate management` | `certificate obtained successfully` |
| --- | --- | --- | --- | --- |
| Base-sha copy, first start | 2 | 1 | 1 | 1 |
| Task head, after the recreate (certificate kept in the volume) | 2 | 1 | 1 | 0 |
| Changed Caddyfile alone, fresh container and empty data | 2 | 1 | not counted | 1 |

The third row is a separate `docker run` of `caddy:2` with the changed Caddyfile and no network.
The recreate window also holds the replaced container's `exiting` shutdown lines.

## The update path (AC4)

`update.sh`, including its `git pull --ff-only`, replaced the Caddyfile on disk. Before any extra step:

- caddy container id and start time: unchanged;
- the file seen inside the container: still the Base-sha digest, while the file on disk had the new digest;
- running logging configuration (admin API): `null`;
- stopped-web check: both markers found (table above).

So **`update.sh` alone did not make Caddy read the change**. After the command at the top: new container id, the
container sees the new digest, the running logging configuration is
`{"logs":{"default":{"exclude":["http.log.error","http.handlers"]}}}`, and the stopped-web check finds 0.

## Tests

At the task head (working tree on 139123d), local PostgreSQL 16 container with the CI roles, the project's pinned
`requirements.txt` in a venv outside the repository:

- `python -m pytest tests/test_log_limits_deploy.py --create-db -rs` -> 23 passed, 1 skipped, 0 failed (3 s). Both
  `test_files_that_must_not_change_are_byte_identical_to_the_base_commit` and
  `test_no_access_log_or_client_address_field_in_the_five_places` are among the passes.
- `python -m pytest --create-db -rs` (full suite, run once) -> **6622 passed, 6 skipped, 0 failed**, 1 warning, in
  2789.46 s (0:46:29). CI base at 139123d (run 51711349803, attempt 2): 6621 passed, 7 skipped. The one test that
  CI skips and ran here is inferred from the counts, not compared test by test. The F-138 flake did not occur.
  Skips: three long timed runs, two opt-in local gunicorn runs, and `test_log_limits_deploy.py:388` (no
  `logrotate` on this machine).

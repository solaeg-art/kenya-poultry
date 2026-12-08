# Hosted test copy on your own web address

A test copy of the platform on a rented host, under a web address you own,
so testers can use it from their own phones and tablets. It runs the
staging configuration `config.settings.hosted_staging`:

- made-up people and numbers only, always (ADR-003);
- no real SMS: the SMS stand-in, with a password-protected test-phones page
  that shows every SMS and lets testers reply;
- the ledger stand-in (Q-078);
- HTTPS only, and cookies sent over HTTPS only.

Before you start, tell the planning team lead which host and web address you
chose. The execution plan names your PC as the staging environment until a
hosted one exists, and criteria are re-run on the hosted copy once it is up.

Never use this for real farmers or real parties. Production is a separate
configuration that waits for the launch preconditions.

There are two ways to run it:
- **On one rented server** (a DigitalOcean Droplet, a Hostinger VPS or
  similar), with `deploy/server`. Everything runs on that one server, and
  one script does the setup. See the next section.
- **On a platform host** that provides the database and HTTPS for you
  (Render, Railway, Fly.io). See "What you need" further down.

## On one rented server (DigitalOcean Droplet, Hostinger VPS)
Hostinger's website hosting and its "import from GitHub" feature cannot run
this platform: they expect a JavaScript (Node.js) site and ask for a
`package.json`. Do not add one, and do not continue as a static website,
which would publish the code. Use a VPS with the Docker template instead.

1. **The server.** Ubuntu 24.04, at least 1 GB of memory (2 GB is more
   comfortable). Any region is fine for a test copy. On a Droplet, the
   "Docker on Ubuntu" image also works. If the server has a cloud firewall
   in the provider's settings, open ports 80 and 443 there.
2. **The web address.** At your domain seller (or the provider's DNS page),
   add an **A record**, for example `test` for `test.yourdomain`, pointing to
   the server's IPv4 address.
3. **A read-only GitHub token,** because the repository is private. On
   GitHub: Settings, Developer settings, Personal access tokens,
   Fine-grained tokens. Give it access to this repository only, with
   **Contents: Read-only**, and a short expiry. Type it only into the
   server's console, never into a chat.
4. **Open the server's console** in the browser (on a Droplet: the
   **Console** button; on Hostinger: Browser terminal). It logs you in as
   root.
5. **Copy the platform onto the server.** Until pull request #1 is merged,
   the files are on the branch named below. When asked, enter your GitHub
   username and, as the password, the token:

   ```
   git clone -b ccr-647dda21-ltic1h https://github.com/solaeg-art/nakuru-poultry-platform.git
   cd nakuru-poultry-platform
   ```
6. **Run the setup** and answer its three questions: the web address, komy's
   made-up test number and a test-phones password (at least 16 characters):

   ```
   bash deploy/server/setup.sh
   ```

   It takes a few minutes. It creates every other password on the server,
   switches on the firewall (SSH, 80 and 443 only), automatic security
   updates and, on a small server, swap, then starts everything.
7. **komy's authenticator.** At the end the script shows a link and a QR
   code once. Add it to the authenticator app on komy's phone straight away.
8. **Open the site:** `https://<your address>/signin/`. The certificate is
   issued as soon as the A record points at the server; if it does not
   work yet, wait a few minutes and try again.

**Updating** to a newer version (it asks for the token again):

```
cd nakuru-poultry-platform
bash deploy/server/update.sh
```

After pull request #1 is merged, switch to the main branch once with
`git checkout main`, then update as above.

**If something looks wrong:** `cd nakuru-poultry-platform/deploy/server`, then
`docker compose ps` shows what is running, and `docker compose logs caddy`
(or `web`, `worker`, `db`) shows its messages.

**Removing the test copy, data included:** `cd nakuru-poultry-platform/deploy/server`,
then `docker compose down -v`. Then delete the server in the provider's settings.

The passwords live only in `deploy/server/.env` and `deploy/server/app.env`
on the server, readable only by root. Never copy or share those files.
Running setup again is refused, so they cannot be overwritten by mistake.

Section 6 ("Use it") and the protection notes below apply to both ways.

## What you need
- **A host** that runs a Docker image and gives you a PostgreSQL 16 database,
  such as Render, Railway or Fly.io. You need two services from the same
  image, a web service and a worker. The repository's `Dockerfile` builds
  the image, so connect the host to the GitHub repository and let it build.
- **A web address** (domain) from any domain seller.
- **About an hour**, all of it in the browser.

## 1. Create the database
In the host's database console, run this once. Replace each `<...>` with
a new long random password, and keep the passwords only in the host's
settings, never in a file or a chat.

```
CREATE ROLE nakuru_app NOLOGIN;
CREATE ROLE nakuru_retention NOLOGIN;
CREATE ROLE nakuru_owner LOGIN CREATEDB PASSWORD '<owner password>' IN ROLE nakuru_app, nakuru_retention;
GRANT nakuru_app, nakuru_retention TO nakuru_owner;
CREATE ROLE nakuru_web LOGIN PASSWORD '<web password>' IN ROLE nakuru_app;
CREATE ROLE nakuru_worker LOGIN PASSWORD '<worker password>' IN ROLE nakuru_app, nakuru_retention;
CREATE ROLE nakuru_ledger_owner LOGIN CREATEDB PASSWORD '<ledger owner password>';
CREATE ROLE nakuru_ledger_app LOGIN PASSWORD '<ledger app password>';
GRANT nakuru_ledger_app TO nakuru_ledger_owner;
CREATE DATABASE nakuru OWNER nakuru_owner;
CREATE DATABASE nakuru_ledger OWNER nakuru_ledger_owner;
CREATE DATABASE nakuru_ledger_copy OWNER nakuru_ledger_owner;
```

These are the same roles as on your PC and in the GitHub build. The web
service uses the app role only. The worker may also take the retention role.

## 2. Enter the settings
Enter these as environment variables (sometimes called "secrets") on **both**
services. Values are examples; use your own.

| Name | Value |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.hosted_staging` |
| `NAKURU_ALLOWED_HOSTS` | your web address, e.g. `test.example.org` (several: comma-separated) |
| `NAKURU_SECRET_KEY` | a random value of at least 50 characters |
| `NAKURU_TEST_PHONES_PASSWORD` | a password of at least 16 characters, only for you and your testers |
| `NAKURU_DB_HOST`, `NAKURU_DB_PORT` | from the host's database page |
| `NAKURU_DB_NAME` | `nakuru` |
| `NAKURU_DB_OWNER_USER`, `NAKURU_DB_OWNER_PASSWORD` | `nakuru_owner` and its password |
| `NAKURU_DB_WEB_USER`, `NAKURU_DB_WEB_PASSWORD` | `nakuru_web` and its password |
| `NAKURU_DB_WORKER_USER`, `NAKURU_DB_WORKER_PASSWORD` | `nakuru_worker` and its password |
| `NAKURU_LEDGER_OWNER_USER`, `NAKURU_LEDGER_OWNER_PASSWORD` | `nakuru_ledger_owner` and its password |
| `NAKURU_LEDGER_APP_USER`, `NAKURU_LEDGER_APP_PASSWORD` | `nakuru_ledger_app` and its password |
| `NAKURU_PHONE_LOOKUP_KEY` | a random value of at least 32 characters |
| `NAKURU_SMS_WEBHOOK_TOKEN` | a random value of at least 32 characters |
| `NAKURU_UPTIME_TOKEN` | a random value of at least 32 characters |

Then set the process for each service:
- web service: `NAKURU_PROCESS=web`, start command
  `gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 2`;
- worker: `NAKURU_PROCESS=worker`, start command `python manage.py worker`.

The site refuses to start if the web address, secret key or test-phones
password is missing, or if that password is shorter than 16 characters.

## 3. Prepare the database (once)
In the host's shell for the web service, run these four commands. Each
starts with `NAKURU_PROCESS=owner`, so it runs as the schema owner:

```
NAKURU_PROCESS=owner python manage.py migrate
NAKURU_PROCESS=owner python manage.py ledger_install
NAKURU_PROCESS=owner python manage.py createcachetable
NAKURU_PROCESS=owner python manage.py create_komy --phone +2547XXXXXXXX
```

- `createcachetable` makes the table behind the test-phones page.
- `create_komy` prints a link for your authenticator app, **once**. Add it to
  the authenticator app on your phone straight away. Use a made-up test
  number for komy, not your real one.

Run `migrate` again after each new version is deployed.

## 4. Point the web address at the host
In the host's settings, add your web address as a custom domain. It shows
one DNS record to add, usually a CNAME. Add that record at your domain
seller. Within an hour the host issues the HTTPS certificate by itself.

## 5. Lock the whole site (recommended)
If the host offers password protection or an access list for the whole
site, switch it on, so only you and your testers can reach it at all. The
test-phones page has its own password either way.

## 6. Use it
- **Sign in:** open `https://<your address>/signin/` and enter a test number.
  Then open `https://<your address>/test-phones/`, enter the test-phones
  password, and read the code there. komy also needs the authenticator app.
- **Add people:** as komy, create made-up groups and parties in the back
  office (Groups; Parties, checks and terms). Use made-up numbers, for example
  in the +2547992xxxxx range.
- **Farmer replies:** when a farmer's phone gets an SMS, reply from it on the
  test-phones page (for example `123456 ACCEPT`). The reply goes through
  the real SMS webhook.
- The worker sends the SMS within about 20 seconds; refresh the test-phones
  page if a message has not appeared yet.

## Log limits on a server copy (7-day promise)
Readers are told that no log we control keeps their internet address longer
than 7 days. On a server copy set up from this repository (the files in
`deploy/server`), the platform's own logs are kept at most 6 days, and the
hosting company keeps its own logs, which we do not control. A new copy gets
the limits from `setup.sh`. A copy that is already set up gets them from the
steps below, without running `setup.sh` again. All of it runs in the browser
console (see [droplet-deploy.md](droplet-deploy.md) for how to open it and
for the copy-and-paste lines).

What the limits are:
- All four containers (`db`, `web`, `worker`, `caddy`) send their output to the
  server's journal (the Docker log driver `journald`, set in `compose.yaml`).
- The journal keeps at most 5 days, in daily files. Every night at 03:30
  (Nairobi) a timer closes the journal's current files, deletes entries older
  than 5 days, deletes old copies of the text logs, and writes a small
  status file: how old the oldest entry is, and when the run happened.
- Firewall logging is switched off.
- The text logs that can receive firewall or kernel lines (`syslog`,
  `kern.log`, `ufw.log`, `messages`) are rotated every day and 5 copies are
  kept. Other files in `/var/log` (for example `auth.log`) keep the server's
  own settings.
- At 04:00 (Nairobi) the app reads the status file and alerts komy by email
  and SMS if the oldest entry is over 6 days old, or the status file is
  missing, or the nightly run is over 2 days old. The app also records what it
  read every day.

Apply it to a copy that is already set up (safe to run twice):

```
cd /root/nakuru-poultry-platform && bash deploy/server/host/apply-host.sh
```

Check it (nothing secret and no address is printed):

```
cd /root/nakuru-poultry-platform && bash deploy/server/host/check-logs.sh
```

A good result:
- `Log driver of each container` shows `journald` for all four.
- `Journal` and `Text logs` each say the oldest entry is 6 days or less old.
  The 6-day limit applies to both lines, and it is the same limit the alert uses
  (the alert watches the journal line). If the `Text logs` line is the old one,
  run the apply step again; the nightly run also removes old text-log copies.
- `Daily run` says it last ran less than a day ago (right after the apply
  step it shows 0 days).
- `Firewall logging: off`.
- `Last 10 runs` lists one line per day, each `finished`, with the oldest
  entry's age and `no alert`. Right after the first apply it can say
  `No run yet`; the first line appears the next morning after 04:00.

What the apply step deletes, and nothing else (the first run removes what was
already over the limit; later runs, and every `update.sh`, only repeat the
trim and find nothing new, and they never rotate a log that is within its
limit): journal entries older
than 5 days; copies of `syslog`, `kern.log`, `ufw.log` and `messages` that
hold any line older than 5 days (the whole copy goes, so some younger lines
go with it); and the stopped containers of this copy (`nakuru-test`) with their
log files. It never touches the database, the Docker volumes, a backup or any
other file in `/var/log`. Running it again changes nothing.

If the check is not good:
- Run the apply step again, then the check.
- `Log driver` is not `journald` for a container: the apply step recreates the
  containers, so run it once more; if it still shows another driver, stop and
  tell the planning team lead.
- `Last ran` is more than 2 days ago, or an alert about log age arrived: run
  `systemctl status nakuru-log-age.timer` and `systemctl start nakuru-log-age.service`
  in the console, then the check.
- Do not paste the console's output into a chat. Describe in words which line
  is not good.

To undo it (the journal and text logs go back to the server's own limits, the
timer is removed, firewall logging goes back to what it was; nothing is
deleted):

```
cd /root/nakuru-poultry-platform && bash deploy/server/host/reverse-host.sh
```

The containers keep logging to the journal until an earlier version of the
files is deployed with `update.sh`. Removing the `log_age` line from
`apps/core/jobs.py` stops the alert.

To test the alert, move the status file out of reach and run the job once:

```
mv /var/lib/nakuru-logs/status /var/lib/nakuru-logs/status.off
cd /root/nakuru-poultry-platform/deploy/server && docker compose exec -T worker python manage.py shell -c "from apps.core import jobs; print(jobs.run_now('log_age'))"
mv /var/lib/nakuru-logs/status.off /var/lib/nakuru-logs/status
```

The second line shows `'alerted': True` and komy gets one alert.

## How the test-phones page is protected
- It exists only in hosted staging; on your PC, in tests and in production
  there is no such page.
- It needs its own password. After 20 wrong passwords in an hour it stops
  accepting any password, the right one included, for the rest of that hour.
  Opening it lasts 8 hours on that device.
- It never shows komy's authenticator code.
- It keeps messages for 24 hours only. Sign-in codes in them expire after
  15 minutes.

The page keeps clear sign-in codes in that table for up to 24 hours. ADR-005
says clear codes are never stored; this is a reading for the test copy only,
the same as the local demo's message file. Confirm it with the planning team
lead.

## Not on the test copy
- No real SMS, and no SMS provider (LP-4 re-runs wait for the contracted
  provider).
- No email is sent: alert emails are written to a file inside the web
  service, which is lost when it restarts.
- No backups are promised; it holds made-up data only. Delete it when you no
  longer need it.

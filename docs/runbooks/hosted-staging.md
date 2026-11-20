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

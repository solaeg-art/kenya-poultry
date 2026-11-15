# Local and staging setup

Synthetic data only, always (ADR-003). Until a hosted staging exists, the
staging configuration on komy's PC is the staging environment for SLICE-001
evidence (komy, 2026-11-15).

## What komy's PC has (installed 2026-11-15)
- Python 3.12.10 (winget, user scope).
- PostgreSQL 16.15 binaries from Maven Central (zonky embedded-postgres),
  unpacked under `%USERPROFILE%\.nakuru-local\pgsql`, data in
  `%USERPROFILE%\.nakuru-local\data`, listening on localhost:5432 only. No
  Windows service: start it with
  `"%USERPROFILE%\.nakuru-local\pgsql\bin\pg_ctl.exe" -D "%USERPROFILE%\.nakuru-local\data" -l "%USERPROFILE%\.nakuru-local\pg.log" start`.
- `%USERPROFILE%\.nakuru-local\app.env`: generated local passwords and keys
  for synthetic data (outside the repository; never commit it).

## Database roles (TB6, ADR-004)
| Role | Use |
| --- | --- |
| `nakuru_owner` | migrations and tests; member of the app and retention roles |
| `nakuru_web` | the web process (`NAKURU_PROCESS=web`): app role only |
| `nakuru_worker` | the worker (`NAKURU_PROCESS=worker`): app role, may take the retention role |
| `nakuru_app` | table privileges; may insert into but never change the event and access logs |
| `nakuru_retention` | the only role that may change log entries (deletion and 3-year retention) |
| `nakuru_ledger_owner`, `nakuru_ledger_app` | the ledger stand-in stores; the app may only append and read |

## Commands
```
python -m venv .venv && .venv\Scripts\pip install -r requirements.txt
set NAKURU_PROCESS=owner && python manage.py migrate --settings=config.settings.staging
python manage.py ledger_install --settings=config.settings.staging
python manage.py create_komy --phone <test number> --settings=config.settings.staging
python manage.py runserver --settings=config.settings.staging          (web)
python manage.py worker --settings=config.settings.staging             (worker)
python -m pytest                                                       (all tests and build checks)
```

## Simulating SMS on staging
The SMS stand-in never contacts a network. Replies are delivered to the real
webhook through `apps.sms.standin.inbound(client, number, text)` from a
shell or a test. Every criterion whose environment names the test SMS
number is re-run against the contracted aggregator's test number before the
first real farmer (LP-2).

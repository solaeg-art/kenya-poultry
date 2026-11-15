# Component inventory: production (EXAMPLE ONLY: placeholder values until SPIKE-008 and SPIKE-002 report)

| Component | Provider | Location | Country | Personal data |
| --- | --- | --- | --- | --- |
| application_host | PLACEHOLDER Kenyan container host | Nairobi | KE | yes |
| database | PLACEHOLDER managed PostgreSQL with point-in-time recovery | Nairobi | KE | yes |
| backups_and_wal_archive | PLACEHOLDER backup store | Nairobi, second site | KE | yes |
| application_logs | PLACEHOLDER host log service, 14-day retention | Nairobi | KE | no |
| ledger_store_primary | PLACEHOLDER write-once store | Nairobi | KE | yes |
| ledger_store_copy | PLACEHOLDER second provider or host | Mombasa | KE | yes |
| sms_aggregator | PLACEHOLDER Kenyan aggregator chosen after SPIKE-002 | Nairobi | KE | yes |
| uptime_monitor | PLACEHOLDER uptime monitor (checks /health/ only) | any | US | no |
| alert_channels | PLACEHOLDER email provider and the aggregator for SMS; payloads carry no personal data | Nairobi | KE | no |

## Result

- Every personal-data component is in Kenya.

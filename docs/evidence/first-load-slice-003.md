# First-load sizes of SLICE-003 views (report-only)

Measured with the test configuration on made-up data (4 approved tips, one opted-out farmer), by the Django test client, signed in as komy. Pages are server-rendered HTML with inline CSS and no script. The budget of about 100 KB per view is report-only.

| View | Path | Bytes |
| --- | --- | --- |
| tips: list, weekday, order, new tip | /komy/tips/ | 17,069 |
| one tip: edit and approve | /komy/tips/<id>/ | 16,017 |
| farmer page with opt-out marks | /komy/farmers/<id>/ | 19,694 |
| back office home | /komy/ | 20,644 |

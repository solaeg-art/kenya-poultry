# First-load sizes per role (report-only)

Measured with the test configuration (same code as staging) on synthetic fixtures, by the Django test client. Each page is self-contained server-rendered HTML with inline CSS and no script, so the HTML size is the whole first load. The budget of about 100 KB per view is report-only (Build-test-constraints).

| Role | Largest view | Bytes | Views measured |
| --- | --- | --- | --- |
| helper | /orders/<id>/ | 3,321 | 8 |
| supplier | /orders/<id>/ | 3,217 | 6 |
| pickup | /orders/<id>/ | 2,614 | 3 |
| komy | /komy/parties/ | 3,308 | 6 |

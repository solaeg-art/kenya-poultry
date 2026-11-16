# First-load sizes of SLICE-002 views (report-only)

Measured with the test configuration on synthetic fixtures (a 10-line chick order on its delivery date), by the Django test client. Pages are server-rendered HTML with inline CSS and no script. The budget of about 100 KB per view is report-only.

| Role | View | Path | Bytes |
| --- | --- | --- | --- |
| pickup | chick order with end-of-day report form | /orders/<id>/ | 25,135 |
| supplier | chick order with take-back buttons | /orders/<id>/ | 21,921 |
| helper | farmer page with chick problem types | /farmers/<id>/ | 15,354 |
| komy | delivery evening | /komy/orders/<id>/evening/ | 18,431 |
| komy | call tasks with outcome form | /komy/call-tasks/ | 15,473 |
| komy | orders with evening links | /komy/orders/ | 14,892 |
| komy | problems | /komy/problems/ | 14,224 |

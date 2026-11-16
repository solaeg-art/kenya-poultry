"""Report-only first-load sizes of the views SLICE-002 adds or changes
(Build-test-constraints, ADR-001: about 100 KB per view; no criterion tests
it). Run with NAKURU_WRITE_EVIDENCE=1 to write
docs/evidence/first-load-slice-002.md."""
import os
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client

from apps.core import clock
from apps.orders import evening
from tests.chicks import at, chick_world, delivered_chick_order, entries
from tests.test_task001_access import signed_in_client
from tests.test_task007_rights import komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def test_measure_first_load_of_slice_002_views(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 17, 0))
    rows = []
    pickup = signed_in_client(Client(), world.agrovet1, "pickup")
    rows.append(("pickup", "chick order with end-of-day report form", f"/orders/{order.id}/",
                 len(pickup.get(f"/orders/{order.id}/").content)))
    evening.submit_report(world.pickup_actor(), order.id, entries(lines, range(8)))
    supplier = signed_in_client(Client(), world.supplier1, "supplier")
    rows.append(("supplier", "chick order with take-back buttons", f"/orders/{order.id}/",
                 len(supplier.get(f"/orders/{order.id}/").content)))
    helper = signed_in_client(Client(), world.helper, "helper")
    rows.append(("helper", "farmer page with chick problem types", f"/farmers/{lines[0].farmer_id}/",
                 len(helper.get(f"/farmers/{lines[0].farmer_id}/").content)))
    k = komy_client(Client(), world)
    for label, path in (("delivery evening", f"/komy/orders/{order.id}/evening/"),
                        ("call tasks with outcome form", "/komy/call-tasks/"),
                        ("orders with evening links", "/komy/orders/"), ("problems", "/komy/problems/")):
        rows.append(("komy", label, path, len(k.get(path).content)))
    assert all(size > 0 for *_, size in rows)
    if os.environ.get("NAKURU_WRITE_EVIDENCE") == "1":
        out = ["# First-load sizes of SLICE-002 views (report-only)", "",
               "Measured with the test configuration on synthetic fixtures (a 10-line chick order on its delivery "
               "date), by the Django test client. Pages are server-rendered HTML with inline CSS and no script. The "
               "budget of about 100 KB per view is report-only.", "",
               "| Role | View | Path | Bytes |", "| --- | --- | --- | --- |"]
        out += [f"| {r} | {label} | {re.sub(r'[0-9a-f-]{36}', '<id>', p)} | {b:,} |" for r, label, p, b in rows]
        Path(settings.BASE_DIR, "docs", "evidence", "first-load-slice-002.md").write_text("\n".join(out) + "\n",
                                                                                         encoding="utf-8")

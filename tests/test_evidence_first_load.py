"""Report-only first-load sizes per role (Build-test-constraints, ADR-001:
about 100 KB per view). No criterion tests the budget and exceeding it fails
nothing. Run with NAKURU_WRITE_EVIDENCE=1 to write
docs/evidence/first-load.md; otherwise the measurement runs and writes
nothing."""
import os
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client

from apps.orders import ordering
from tests import factories
from tests.test_task001_access import signed_in_client
from tests.test_task007_rights import komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def test_measure_first_load_per_role(world):
    farmer = factories.register_farmer(world)
    order = factories.open_order(world)
    ordering.join(world.helper_actor(), order.id, farmer.id, 3)
    views = {
        "helper": (world.helper, ["/", "/farmers/", f"/farmers/{farmer.id}/", "/farmers/register/", "/orders/",
                                  f"/orders/{order.id}/", "/problems/", "/support/"]),
        "supplier": (world.supplier1, ["/", "/prices/", "/orders/", "/orders/new/", f"/orders/{order.id}/", "/problems/"]),
        "pickup": (world.agrovet1, ["/", "/orders/", f"/orders/{order.id}/"]),
    }
    rows = []
    for role, (party, paths) in views.items():
        c = signed_in_client(Client(), party, role)
        sizes = [(p, len(c.get(p).content)) for p in paths]
        largest = max(sizes, key=lambda x: x[1])
        rows.append((role, largest[0], largest[1], len(paths)))
    k = komy_client(Client(), world)
    komy_paths = ["/komy/", "/komy/parties/", "/komy/farmers/", "/komy/orders/", "/komy/report/", "/komy/switches/"]
    sizes = [(p, len(k.get(p).content)) for p in komy_paths]
    largest = max(sizes, key=lambda x: x[1])
    rows.append(("komy", largest[0], largest[1], len(komy_paths)))
    assert all(size > 0 for _, _, size, _ in rows)
    if os.environ.get("NAKURU_WRITE_EVIDENCE") == "1":
        lines = ["# First-load sizes per role (report-only)", "",
                 "Measured with the test configuration (same code as staging) on synthetic fixtures, by the Django test client. Each page is "
                 "self-contained server-rendered HTML with inline CSS and no script, so the HTML size is the whole "
                 "first load. The budget of about 100 KB per view is report-only (Build-test-constraints).", "",
                 "| Role | Largest view | Bytes | Views measured |", "| --- | --- | --- | --- |"]
        lines += [f"| {r} | {re.sub(r'[0-9a-f-]{36}', '<id>', p)} | {b:,} | {n} |" for r, p, b, n in rows]
        Path(settings.BASE_DIR, "docs", "evidence", "first-load.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

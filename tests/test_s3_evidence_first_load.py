"""Report-only first-load sizes of the views SLICE-003 adds or changes
(ADR-001: about 100 KB per view; no criterion tests it). Run with
NAKURU_WRITE_EVIDENCE=1 to write docs/evidence/first-load-slice-003.md."""
import os
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client

from apps.academy.models import AcademyContent
from apps.sms import inbound
from tests import factories
from tests.test_task007_rights import komy_client
from tests.tips import make_tips

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def test_measure_first_load_of_slice_003_views(world):
    make_tips(world.komy, 4)
    farmer = factories.register_farmer(world)
    inbound.handle("S1", farmer.test_phone, "STOP")
    tip = AcademyContent.objects.order_by("position").first()
    k = komy_client(Client(), world)
    rows = []
    for label, path in (("tips: list, weekday, order, new tip", "/komy/tips/"),
                        ("one tip: edit and approve", f"/komy/tips/{tip.id}/"),
                        ("farmer page with opt-out marks", f"/komy/farmers/{farmer.id}/"),
                        ("back office home", "/komy/")):
        response = k.get(path)
        assert response.status_code == 200
        rows.append((label, path, len(response.content)))
    if os.environ.get("NAKURU_WRITE_EVIDENCE") == "1":
        out = ["# First-load sizes of SLICE-003 views (report-only)", "",
               "Measured with the test configuration on made-up data (4 approved tips, one opted-out farmer), by "
               "the Django test client, signed in as komy. Pages are server-rendered HTML with inline CSS and no "
               "script. The budget of about 100 KB per view is report-only.", "",
               "| View | Path | Bytes |", "| --- | --- | --- |"]
        out += [f"| {label} | {re.sub(r'[0-9a-f-]{36}', '<id>', p)} | {b:,} |" for label, p, b in rows]
        Path(settings.BASE_DIR, "docs", "evidence", "first-load-slice-003.md").write_text("\n".join(out) + "\n",
                                                                                         encoding="utf-8")

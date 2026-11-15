"""Build checks. Any failure here fails the build.

TASK-001 AC4 (VER-102): unscoped farmer-data reads and non-allow-listed
admin registrations fail the build; log tables have no name or phone column.
TASK-004 AC5 (VER-016): an order SMS template without the role line fails.
TASK-008 AC5 (VER-030): a farmer template without Swahili, or a missing
Swahili keyword, fails.
TASK-002 AC6 (VER-103): every farmer SMS within 3 segments in both languages.
TASK-003 AC6 (VER-015) and TASK-005 AC5 (VER-020): no fee, no money path.
"""
import textwrap

import pytest
from django.contrib import admin
from django.db import models

from apps.core import buildchecks
from apps.sms import catalogue


# ------------------------------------------------------------ TASK-001 AC4


def test_codebase_has_no_unscoped_farmer_reads():
    assert buildchecks.unscoped_reads() == []


def test_probe_view_with_unscoped_read_fails_the_build(tmp_path):
    probe_dir = tmp_path / "web"
    probe_dir.mkdir()
    (probe_dir / "views.py").write_text(textwrap.dedent("""
        from apps.farmers.models import Farmer

        def probe(request):
            return list(Farmer.objects.all())
    """))
    violations = buildchecks.unscoped_reads(root=tmp_path)
    assert violations and "direct read of farmer data" in violations[0]


def test_probe_job_with_raw_sql_fails_the_build(tmp_path):
    (tmp_path / "jobs.py").write_text('def probe(cursor):\n    cursor.execute("SELECT * FROM farmers_farmer")\n')
    assert buildchecks.unscoped_reads(root=tmp_path)


@pytest.mark.django_db(databases=["default", "audit"])
def test_unscoped_read_raises_at_runtime():
    from apps.core.guard import UnscopedAccess
    from apps.farmers.models import Farmer

    with pytest.raises(UnscopedAccess):
        list(Farmer.objects.all())


def test_admin_holds_only_allow_listed_models():
    assert buildchecks.admin_violations() == []


def test_probe_admin_registration_fails_the_build():
    from apps.farmers.models import Farmer

    admin.site.register(Farmer)
    try:
        assert "farmers.farmer" in buildchecks.admin_violations()
    finally:
        admin.site.unregister(Farmer)
    assert buildchecks.admin_violations() == []


def test_log_tables_have_no_name_or_phone_column():
    assert buildchecks.log_column_violations() == []


@pytest.mark.django_db(databases=["default", "audit"])
def test_admin_change_is_written_to_event_log(komy):
    from django.contrib.admin.models import ADDITION, LogEntry
    from django.contrib.contenttypes.models import ContentType

    from apps.core.models import EventLog
    from apps.orders.models import Product

    product = Product.objects.create(name="Synthetic grower mash", input_type="grower mash", product_class="feed", unit="bags")
    LogEntry.objects.log_actions(user_id=komy.account_id, queryset=[product], action_flag=ADDITION, single_object=True)
    assert EventLog.objects.filter(action="admin.added", record_type="orders.product", record_id=str(product.id)).exists()
    assert ContentType.objects.get_for_model(Product)


@pytest.mark.django_db(databases=["default", "audit"])
def test_logs_are_append_only_for_the_app_role():
    from django.db import DatabaseError, connection, transaction

    from apps.core import audit

    entry = audit.event(None, "probe.entry")
    with pytest.raises(DatabaseError):
        with transaction.atomic():
            with connection.cursor() as c:
                c.execute("SET LOCAL ROLE nakuru_app")
                c.execute("UPDATE core_eventlog SET action = 'changed' WHERE id = %s", [entry.id])
    with pytest.raises(DatabaseError):
        with transaction.atomic():
            with connection.cursor() as c:
                c.execute("SET LOCAL ROLE nakuru_app")
                c.execute("DELETE FROM core_eventlog WHERE id = %s", [entry.id])
    with transaction.atomic():
        with connection.cursor() as c:
            c.execute("SET LOCAL ROLE nakuru_retention")
            c.execute("UPDATE core_eventlog SET actor_id = '' WHERE id = %s", [entry.id])


# ------------------------------------------------ catalogue build checks


def test_every_order_template_carries_the_role_line():
    assert buildchecks.role_line_violations() == []


def test_probe_order_template_without_role_line_fails_the_build():
    probe = {**catalogue.TEMPLATES, "probe.order": {"farmer": True, "order": True, "en": "Order {ref}.", "sw": "Oda {ref}."}}
    assert buildchecks.role_line_violations(probe) == ["probe.order (en) lacks the role line",
                                                       "probe.order (sw) lacks the role line"]


def test_catalogue_complete_in_both_languages():
    assert buildchecks.catalogue_completeness_violations() == []


def test_probe_template_without_swahili_fails_the_build():
    probe = {**catalogue.TEMPLATES, "probe.notice": {"farmer": True, "order": False, "en": "Hello.", "sw": ""}}
    assert buildchecks.catalogue_completeness_violations(probe) == ["probe.notice lacks its sw version"]


def test_missing_swahili_keyword_fails_the_build():
    probe = {**catalogue.KEYWORDS, "HELP": {"en": "HELP", "sw": ""}}
    assert buildchecks.catalogue_completeness_violations(keywords=probe) == ["keyword HELP lacks its sw form"]


def test_every_farmer_sms_within_three_segments_both_languages():
    assert buildchecks.segment_violations() == []


def test_no_sms_template_carries_farm_or_repayment_data():
    assert buildchecks.tb5_violations() == []


# ----------------------------------------------- no fees, no money paths


def test_no_fee_commission_or_subscription_anywhere():
    assert buildchecks.fee_violations() == []


def test_no_money_path_or_payment_integration():
    assert buildchecks.money_path_violations() == []


def test_fee_probe_field_is_detected():
    class Probe(models.Model):
        platform_fee = models.DecimalField(max_digits=5, decimal_places=2)

        class Meta:
            app_label = "orders"
            managed = False

    try:
        assert any("platform_fee" in v for v in buildchecks.fee_violations())
    finally:
        from django.apps import apps as django_apps

        del django_apps.all_models["orders"]["probe"]
        django_apps.clear_cache()

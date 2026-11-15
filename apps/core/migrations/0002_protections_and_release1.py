"""Database-level protections and release-1 configuration.

- Event and access logs are append-only for every application path: the
  app role may insert and read but not update or delete; a trigger refuses
  UPDATE and DELETE unless the session has taken the separate retention
  role (ADR-004).
- The app and retention roles get their table privileges; the app role
  owns no superuser rights and runs no schema change (TB6).
- A join after an order's close is refused by a database check (04 Failure
  flows).
- Release-1 switches (ADR-008, DEC-006), the first notice version, terms
  versions and the pilot report definition.
"""
from django.db import migrations

ROLES_SQL = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nakuru_app') THEN
        CREATE ROLE nakuru_app NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nakuru_retention') THEN
        CREATE ROLE nakuru_retention NOLOGIN;
    END IF;
END $$;
"""

GRANTS_SQL = """
GRANT USAGE ON SCHEMA public TO nakuru_app, nakuru_retention;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO nakuru_app, nakuru_retention;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO nakuru_app, nakuru_retention;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO nakuru_app, nakuru_retention;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO nakuru_app, nakuru_retention;
REVOKE UPDATE, DELETE, TRUNCATE ON core_eventlog, core_accesslog FROM nakuru_app;
"""

LOG_TRIGGER_SQL = """
CREATE OR REPLACE FUNCTION nk_logs_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF current_user <> 'nakuru_retention' THEN
        RAISE EXCEPTION 'event and access logs are append-only (ADR-004)';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER nk_eventlog_append_only BEFORE UPDATE OR DELETE ON core_eventlog
    FOR EACH ROW EXECUTE FUNCTION nk_logs_append_only();
CREATE TRIGGER nk_accesslog_append_only BEFORE UPDATE OR DELETE ON core_accesslog
    FOR EACH ROW EXECUTE FUNCTION nk_logs_append_only();
"""

LOG_TRIGGER_REVERSE = """
DROP TRIGGER IF EXISTS nk_eventlog_append_only ON core_eventlog;
DROP TRIGGER IF EXISTS nk_accesslog_append_only ON core_accesslog;
DROP FUNCTION IF EXISTS nk_logs_append_only();
"""

JOIN_CHECK_SQL = """
CREATE OR REPLACE FUNCTION nk_refuse_join_after_close() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE o record;
BEGIN
    SELECT state, close_at INTO o FROM orders_grouporder WHERE id = NEW.order_id;
    IF o.state <> 'open' OR o.close_at IS NULL OR NEW.joined_at >= o.close_at THEN
        RAISE EXCEPTION 'order closed' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER nk_orderline_join_before_close BEFORE INSERT ON orders_orderline
    FOR EACH ROW EXECUTE FUNCTION nk_refuse_join_after_close();
"""

JOIN_CHECK_REVERSE = """
DROP TRIGGER IF EXISTS nk_orderline_join_before_close ON orders_orderline;
DROP FUNCTION IF EXISTS nk_refuse_join_after_close();
"""

TERMS = {
    "helper": [
        "Act only for farmers who chose you, and only with their agreement.",
        "Never give a farmer's details to anyone outside the platform.",
        "Report a lost phone or any suspected data leak to komy within 24 hours.",
        "Never enter a code or acceptance for a farmer: only the farmer replies.",
    ],
    "supplier": [
        "Post your true single-buyer ex-depot price and keep your lock until delivery or cancellation.",
        "Deliver on the stated date to the group's pickup agrovet.",
        "Refund any deposit within 7 days of a cancellation or a farmer leaving before close.",
        "Use farmers' details only for their orders and report any suspected data leak to komy within 24 hours.",
    ],
    "pickup": [
        "Receive deliveries for your groups and record each farmer's collection on delivery day.",
        "Use farmers' details only to hand over their orders.",
        "Report a lost phone or any suspected data leak to komy within 24 hours.",
    ],
}


def seed(apps, schema_editor):
    Switch = apps.get_model("core", "Switch")
    FinancingPreconditions = apps.get_model("core", "FinancingPreconditions")
    NoticeVersion = apps.get_model("farmers", "NoticeVersion")
    TermsVersion = apps.get_model("parties", "TermsVersion")
    ReportDefinition = apps.get_model("privacy", "ReportDefinition")
    import datetime as dt

    from apps.core.switches import RELEASE_1

    for key, on in RELEASE_1.items():
        Switch.objects.get_or_create(key=key, defaults={"on": on})
    FinancingPreconditions.objects.get_or_create(id=1)
    NoticeVersion.objects.get_or_create(
        version="v1.0",
        defaults={
            "lawful_basis": "performance of the farmer's order (contract, Q-046)",
            "recipients": [
                "the helper the farmer chose (name, phone, group, order details)",
                "the supplier of each order the farmer joins (name, phone, quantities)",
                "the pickup agrovet of each order the farmer joins (name, phone, quantities, collection)",
                "komy, who keeps the records as controller",
            ],
            "request_route": "Call or SMS komy's support number to see, correct or delete your data.",
            "current": True,
        },
    )
    for role, duties in TERMS.items():
        TermsVersion.objects.get_or_create(
            role=role, version="v1.0",
            defaults={"text": f"Platform terms for the {role} role, version 1.0 (draft for komy's approval).",
                      "duties": duties, "current": True},
        )
    ReportDefinition.objects.get_or_create(
        version="v1.0",
        defaults={
            "text": (
                "FR-014 pilot report, any date D (East Africa Time). A farmer has a group order when one of their "
                "order lines was live at the close of an order that went ahead. Farmers with at least one group "
                "order: identified farmers with such a line in an order closed on or before D, plus first-order "
                "daily totals up to D. Reorder share: of farmers whose first group order closed on or before "
                "31 May 2027 (and on or before D), the share with a next group order of the same input type closed "
                "on or before D and on or before 30 Sep 2027 (Q-051; broilers read the same way, A-002); identified "
                "records plus cohort daily totals. Total input value: sum of locked price times quantity over those "
                "lines, plus input-value daily totals up to D. Guardrail flags: every order held for a lock above "
                "its reference, with its outcome (relocked or cancelled). Orders that went ahead above the "
                "reference: count of went-ahead orders whose close snapshot shows the lock above the reference."
            ),
            "cohort_cutoff": dt.date(2027, 5, 31),
            "measurement_date": dt.date(2027, 9, 30),
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
        ("parties", "0001_initial"),
        ("farmers", "0001_initial"),
        ("sms", "0001_initial"),
        ("orders", "0001_initial"),
        ("privacy", "0001_initial"),
        ("ops", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(ROLES_SQL, migrations.RunSQL.noop),
        migrations.RunSQL(GRANTS_SQL, migrations.RunSQL.noop),
        migrations.RunSQL(LOG_TRIGGER_SQL, LOG_TRIGGER_REVERSE),
        migrations.RunSQL(JOIN_CHECK_SQL, JOIN_CHECK_REVERSE),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]

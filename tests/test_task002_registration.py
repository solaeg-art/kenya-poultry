"""TASK-002: a farmer on a phone only they use registers through a helper and
accepts the joining notice by their own SMS. Runs against the staging SMS
stand-in. Synthetic data only."""
import datetime as dt
import logging

import pytest
from django.db import connection

from apps.core import clock, policy
from apps.core.models import EventLog
from apps.farmers import registration
from apps.farmers.models import Farmer, NoticeAcceptance, Phone
from apps.ledger.standin import StandInLedger
from apps.orders import ordering
from apps.sms import catalogue, inbound, outbox, segments
from apps.sms import standin as sms
from apps.sms.models import OutboxMessage, SmsMessage
from tests import factories

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def farmers_count():
    with policy.system_scope("test"):
        return Farmer.objects.count()


def get_farmer(farmer_id):
    with policy.system_scope("test"):
        return Farmer.objects.get(id=farmer_id)


# ------------------------------------------------------------------- AC1


@pytest.mark.parametrize("segment,flock", [("broiler", 500), ("layer", 2000), ("kienyeji", 900)])
def test_ac1_eligible_farmers_start_registration(world, segment, flock):
    outcome = registration.register(world.helper_actor(), name="Synthetic Eligible", county="Nakuru",
                                    segment=segment, flock_size=flock, language="en", phone=factories.number())
    assert get_farmer(outcome.farmer_id).status == Farmer.STATUS_PENDING


@pytest.mark.parametrize("typed,stored", [
    ("Baringo", "Baringo"), ("nairobi city", "Nairobi"), ("Murang'a County", "Murang'a"),
    ("taita taveta", "Taita-Taveta"), ("Nakuru", "Nakuru"),
])
def test_ac1_farmers_in_any_kenyan_county_are_eligible(world, typed, stored):
    outcome = registration.register(world.helper_actor(), name="Synthetic Kenyan", county=typed,
                                    segment="layer", flock_size=100, language="en", phone=factories.number())
    farmer = get_farmer(outcome.farmer_id)
    assert farmer.status == Farmer.STATUS_PENDING and farmer.county == stored


def test_register_page_lists_every_kenyan_county(world, client):
    page = _helper_client(world, client).get("/farmers/register/").content.decode()
    assert len(registration.KENYA_COUNTIES) == 47
    assert all(f'<option value="{c}"' in page for c in ("Baringo", "Mombasa", "Nakuru", "West Pokot"))


@pytest.mark.parametrize("county,segment,flock,reason", [
    ("Nakuru", "broiler", 501, "500 birds"),
    ("Kampala", "layer", 100, "farmers in Kenya only"),
    ("", "layer", 100, "farmers in Kenya only"),
])
def test_ac1_ineligible_refused_with_reason_and_no_record(world, client, county, segment, flock, reason):
    before = farmers_count()
    c = _helper_client(world, client)
    response = c.post("/farmers/register/", {"name": "Synthetic Refused", "county": county, "segment": segment,
                                             "flock_size": flock, "language": "en", "phone": factories.number()})
    assert response.status_code == 400 and reason in response.content.decode()
    assert farmers_count() == before


def _helper_client(world, client):
    from tests.test_task001_access import signed_in_client

    return signed_in_client(client, world.helper, "helper")


# ------------------------------------------------------------------- AC2


def test_ac2_completes_only_on_code_accept_from_registered_number(world, client):
    phone = factories.number()
    c = _helper_client(world, client)
    response = c.post("/farmers/register/", {"name": "Synthetic Waiting", "county": "Nakuru", "segment": "layer",
                                             "flock_size": 150, "language": "en", "phone": phone})
    body = response.content.decode()
    assert "Waiting for the farmer" in body
    code = factories.code_sent_to(phone)
    assert code and code not in body                      # the helper screen never shows the code
    with policy.system_scope("test"):
        farmer = Phone.objects.get(lookup_key=__import__("apps.farmers.phones", fromlist=["x"]).lookup_key(phone)).farmer

    # A reply from another number (a second test number) is refused.
    other = factories.number()
    assert inbound.handle("MSG-OTHER", other, f"{code} ACCEPT") == "unknown_number"
    # A helper-entered acceptance: the helper's own number sends it.
    assert inbound.handle("MSG-HELPER", world.helper.phone, f"{code} ACCEPT") == "unknown_number"
    assert get_farmer(farmer.id).status == Farmer.STATUS_PENDING

    # No order can be joined before completion.
    order = factories.open_order(world)
    with pytest.raises(ordering.OrderRefused):
        ordering.join(world.helper_actor(), order.id, farmer.id, 3)

    clock.advance(minutes=14)
    assert inbound.handle("MSG-OK", phone, f"{code} accept") == "registered"
    assert get_farmer(farmer.id).status == Farmer.STATUS_REGISTERED


def test_ac2_expired_code_gets_new_code_and_records_nothing(world):
    farmer = factories.register_farmer(world, complete=False)
    code = factories.code_sent_to(farmer.test_phone)
    clock.advance(minutes=16)
    assert inbound.handle("MSG-LATE", farmer.test_phone, f"{code} ACCEPT") == "code_expired"
    assert get_farmer(farmer.id).status == Farmer.STATUS_PENDING
    with policy.system_scope("test"):
        assert not NoticeAcceptance.objects.filter(farmer_id=farmer.id).exists()
    new_code = factories.code_sent_to(farmer.test_phone)
    assert new_code and new_code != code
    assert inbound.handle("MSG-NEW", farmer.test_phone, f"{new_code} ACCEPT") == "registered"


# ------------------------------------------------------------------- AC3


def test_ac3_party_numbers_barred_except_lead_farmer_for_themselves(world):
    for party in (world.helper, world.agrovet1, world.supplier1):
        with pytest.raises(registration.PhoneRefused):
            registration.register(world.helper_actor(), name="Synthetic X", county="Nakuru", segment="layer",
                                  flock_size=50, language="en", phone=party.phone)
    lead = factories.make_party(world.komy, "helper", ["helper"], lead_farmer=True)
    outcome = registration.register(world.helper_actor(), name="Synthetic Lead Farmer", county="Nakuru",
                                    segment="layer", flock_size=80, language="en", phone=lead.phone,
                                    lead_farmer_party=lead)
    assert get_farmer(outcome.farmer_id).lead_farmer_party_id == lead.id
    other_helper = factories.make_party(world.komy, "helper", ["helper"], lead_farmer=True)
    with pytest.raises(registration.PhoneRefused):     # a lead farmer's number for someone else
        registration.register(world.helper_actor(), name="Synthetic Y", county="Nakuru", segment="layer",
                              flock_size=50, language="en", phone=other_helper.phone, lead_farmer_party=lead)


def test_ac3_shared_phone_refused_with_q071_message_and_nothing_stored(world, client):
    registered = factories.register_farmer(world)
    before = farmers_count()
    c = _helper_client(world, client)
    response = c.post("/farmers/register/", {"name": "Synthetic Household Member", "county": "Nakuru",
                                             "segment": "layer", "flock_size": 40, "language": "sw",
                                             "phone": registered.test_phone})
    assert response.status_code == 400
    assert "cannot take a shared phone yet" in response.content.decode()
    assert farmers_count() == before
    factories.deliver_outbox()
    sw_text = catalogue.render("reg.shared_phone", "sw", {})
    assert sms.last_to(registered.test_phone).body == sw_text
    with policy.system_scope("test"):
        assert not Farmer.objects.filter(name="Synthetic Household Member").exists()
    assert not EventLog.objects.filter(detail__icontains="Household").exists()


def test_ac3_number_change_needs_code_and_komy_identity_call(world):
    farmer = factories.register_farmer(world)
    new_number = factories.number()
    with pytest.raises(registration.PhoneRefused):          # no identity call yet
        registration.request_number_change(world.komy, farmer.id, new_number)
    registration.record_identity_call(world.komy, farmer.id, "number_change", "confirmed")
    registration.request_number_change(world.komy, farmer.id, new_number)
    code = factories.code_sent_to(new_number)
    wrong = "111111" if code != "111111" else "222222"
    assert inbound.handle("MSG-NC1", new_number, f"{wrong} ACCEPT") == "number_change_code_wrong"
    with policy.system_scope("test"):
        assert Phone.objects.get(farmer_id=farmer.id).number == farmer.test_phone   # not changed without the code
    assert inbound.handle("MSG-NC2", new_number, f"{code} ACCEPT") == "number_changed"
    with policy.system_scope("test"):
        assert Phone.objects.get(farmer_id=farmer.id).number == new_number


# ------------------------------------------------------------------- AC4


def test_ac4_unaccepted_registration_purged_at_day_14_with_ledger_entry(world, fresh_ledger, caplog):
    start = clock.now()
    day14 = factories.register_farmer(world, complete=False)
    clock.set(start + dt.timedelta(days=1))
    day13 = factories.register_farmer(world, complete=False)
    clock.set(start + dt.timedelta(days=14, minutes=1))
    with caplog.at_level(logging.INFO):
        assert registration.purge_unaccepted() == 1
    with policy.system_scope("test"):
        assert not Farmer.objects.filter(id=day14.id).exists()
        assert Farmer.objects.filter(id=day13.id).exists()
    entries = [e for e in StandInLedger().read_from(1) if e.action == "purge"]
    assert len(entries) == 1 and str(day14.id) in entries[0].ids
    log = EventLog.objects.get(action="job.purge_unaccepted")
    assert log.detail == {"count": 1} and log.subject == ""
    assert day14.name not in caplog.text and day14.test_phone not in caplog.text


# ------------------------------------------------------------------- AC5


def test_ac5_notice_names_recipients_route_and_lawful_basis(world):
    farmer = factories.register_farmer(world, language="en", complete=False)
    factories.deliver_outbox()
    notice_en = [m.body for m in sms.messages_to(farmer.test_phone) if "Welcome" in m.body][0]
    for role_words in ("helper you chose", "supplier", "pickup agrovet"):
        assert role_words in notice_en
    assert "see, correct or delete your data" in notice_en
    sw_farmer = factories.register_farmer(world, language="sw", complete=False)
    factories.deliver_outbox()
    assert any("msaidizi uliyemchagua" in m.body for m in sms.messages_to(sw_farmer.test_phone))
    from apps.farmers.models import NoticeVersion

    notice = NoticeVersion.objects.get(current=True)
    assert notice.lawful_basis.startswith("performance of the farmer's order")
    for f in (farmer, sw_farmer, factories.register_farmer(world)):
        if f.status != Farmer.STATUS_REGISTERED:
            factories.accept(f, f.test_phone)
        with policy.system_scope("test"):
            acc = NoticeAcceptance.objects.get(farmer_id=f.id)
        assert acc.notice_version == notice and acc.language == get_farmer(f.id).language and acc.accepted_at
        assert acc.inbound_message_id


# ------------------------------------------------------------------- AC6


@pytest.fixture
def member(world):
    farmer = factories.register_farmer(world)
    order = factories.open_order(world)
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 4)
    return farmer, line


def _no_change_and_one_clarify(farmer, text, msg_id):
    with policy.system_scope("test"):
        before = OutboxMessage.objects.filter(farmer_id=farmer.id, template_id="reply.clarify").count()
    assert inbound.handle(msg_id, farmer.test_phone, text) == "clarified"
    with policy.system_scope("test"):
        assert OutboxMessage.objects.filter(farmer_id=farmer.id, template_id="reply.clarify").count() == before + 1


def test_ac6_each_form_triggers_only_its_action(member):
    farmer, line = member
    assert inbound.handle("G1", farmer.test_phone, "HELP") == "help_sent"
    assert inbound.handle("G2", farmer.test_phone, "msaada") == "help_sent"
    assert inbound.handle("G3", farmer.test_phone, "QUIT") == "quit_confirmation_sent"
    from apps.farmers.membership import has_left

    with policy.system_scope("test"):
        assert not has_left(get_farmer(farmer.id))                # QUIT alone changes nothing
    assert inbound.handle("G4", farmer.test_phone, f"ghairi {line.ref}") == "line_left"
    with policy.system_scope("test"):
        assert not has_left(get_farmer(farmer.id))                # CANCEL never sets a left date


def test_ac6_ambiguous_forms_record_nothing_and_get_one_clarifying_sms(member):
    farmer, line = member
    _no_change_and_one_clarify(farmer, "CANCEL", "A1")                       # needs a reference
    _no_change_and_one_clarify(farmer, "QUIT YES", "A2")                     # needs a reference
    _no_change_and_one_clarify(farmer, "BANANA 123", "A4")                   # unknown keyword
    _no_change_and_one_clarify(farmer, f"CANCEL {line.ref} QUIT", "A5")      # two actions
    with policy.system_scope("test"):
        line.refresh_from_db()
    assert line.status == "joined"


def test_ac6_redelivered_message_recorded_once(member, client):
    farmer, line = member
    msg_id, r1 = sms.inbound(client, farmer.test_phone, f"CANCEL {line.ref}", message_id="SI-REPLAY-1")
    _, r2 = sms.inbound(client, farmer.test_phone, f"CANCEL {line.ref}", message_id="SI-REPLAY-1")
    assert r1.status_code == r2.status_code == 200
    with policy.system_scope("test"):
        assert SmsMessage.objects.filter(direction="in", aggregator_id="SI-REPLAY-1").count() == 1
        assert OutboxMessage.objects.filter(farmer_id=farmer.id, template_id="order.left").count() == 1


def test_ac6_webhook_verification(member, client):
    farmer, _ = member
    _, bad_token = sms.inbound(client, farmer.test_phone, "HELP", token="wrong-token")
    _, bad_source = sms.inbound(client, farmer.test_phone, "HELP", remote_addr="203.0.113.9")
    assert bad_token.status_code == 403 and bad_source.status_code == 403


def test_ac6_no_code_in_stored_text_logs_or_backups(world, caplog):
    with caplog.at_level(logging.DEBUG):
        farmer = factories.register_farmer(world, complete=False)
        code = factories.code_sent_to(farmer.test_phone)
        assert inbound.handle("CODE-1", farmer.test_phone, f"{code} ACCEPT") == "registered"
        bad = inbound.handle("CODE-2", farmer.test_phone, f"{code} xyz")
    assert bad == "clarified"
    assert code not in caplog.text
    # Search every text column of every table, as a backup would hold it.
    with connection.cursor() as cursor:
        cursor.execute("""SELECT table_name, column_name FROM information_schema.columns
                          WHERE table_schema = 'public' AND data_type IN ('text', 'character varying', 'jsonb')""")
        columns = cursor.fetchall()
        hits = []
        for table, column in columns:
            cursor.execute(f'SELECT count(*) FROM "{table}" WHERE "{column}"::text LIKE %s', [f"%{code}%"])
            if cursor.fetchone()[0]:
                hits.append(f"{table}.{column}")
    assert hits == []
    with policy.system_scope("test"):
        masked = SmsMessage.objects.get(aggregator_id="CODE-2").masked_text
    assert masked == "###### XYZ".replace("XYZ", "xyz")


def test_ac6_outbox_survives_worker_crash(world, monkeypatch):
    farmer = factories.register_farmer(world, complete=False)
    from apps.sms import standin as standin_module

    def crash(self, to, body, key):
        raise RuntimeError("worker killed mid-send")

    monkeypatch.setattr(standin_module.StandInAdapter, "send", crash)
    with pytest.raises(RuntimeError):
        outbox.send_due()
    with policy.system_scope("test"):
        assert OutboxMessage.objects.filter(farmer_id=farmer.id, status="queued").count() == 2
    monkeypatch.undo()
    assert outbox.send_due()["sent"] >= 2
    assert len(sms.messages_to(farmer.test_phone)) == 2


def test_ac6_failed_sends_retry_three_times_then_alert(world):
    farmer = factories.register_farmer(world, complete=False)
    sms.STATE.fail_all = True
    for minutes in (0, 5, 10, 15):
        clock.advance(minutes=minutes)
        outbox.send_due()
    with policy.system_scope("test"):
        statuses = set(OutboxMessage.objects.filter(farmer_id=farmer.id).values_list("status", flat=True))
    assert statuses == {"failed"}
    from apps.core.models import Alert

    assert Alert.objects.filter(kind="sms_failed").count() == 2


def test_ac6_order_templates_within_three_segments_both_languages():
    for template_id, t in catalogue.TEMPLATES.items():
        if t["order"]:
            for lang in ("en", "sw"):
                values = {**catalogue.keyword_values(lang), "role_line": catalogue.ROLE_LINE[lang], **catalogue.SAMPLE}
                assert segments.count(t[lang].format(**values)) <= 3, (template_id, lang)


def test_segment_counter_gsm7_and_ucs2():
    assert segments.count("a" * 160) == 1 and segments.count("a" * 161) == 2
    assert segments.count("é" * 160) == 1                     # é is in GSM-7
    assert segments.count("ŵ" * 70) == 1 and segments.count("ŵ" * 71) == 2


# ------------------------------------------------------------------- AC7


REGISTRATION_TEMPLATES = ["reg.notice", "reg.code", "reg.confirmed", "reg.shared_phone", "reg.number_change_code",
                          "reply.clarify", "reply.help", "reply.code_expired", "reply.expired", "reply.try_again"]


def test_ac7_registration_templates_exist_in_both_languages():
    for template_id in REGISTRATION_TEMPLATES:
        t = catalogue.TEMPLATES[template_id]
        assert t["en"].strip() and t["sw"].strip(), template_id


@pytest.mark.parametrize("language", ["en", "sw"])
def test_ac7_each_sms_in_the_farmers_language(world, language):
    farmer = factories.register_farmer(world, language=language)
    factories.deliver_outbox()
    with policy.system_scope("test"):
        msgs = list(OutboxMessage.objects.filter(farmer_id=farmer.id))
    assert msgs and all(m.language == language for m in msgs)
    expected = catalogue.render("reg.confirmed", language, {"support": "x"}).split("x")[0]
    assert any(m.body.startswith(expected) for m in msgs)

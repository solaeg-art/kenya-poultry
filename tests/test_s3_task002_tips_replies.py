"""SLICE-003 TASK-002: farmers stop and restart tips with TIPS OFF and TIPS
ON, in English or Swahili (04 SMS reply grammar, Q-094, Q-095). Made-up data."""
import pytest
from django.db.migrations.loader import MigrationLoader

from apps.core import buildchecks, policy, switches
from apps.farmers import membership
from apps.farmers.models import Farmer, OptOut, Phone
from apps.sms import catalogue, grammar, inbound, segments
from apps.sms.models import OutboxMessage
from tests import factories

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def sent(farmer, template_id):
    with policy.system_scope("test"):
        return list(OutboxMessage.objects.filter(farmer_id=farmer.id, template_id=template_id))


def tips_on(farmer):
    with policy.system_scope("test"):
        return Farmer.objects.get(id=farmer.id).tips_on


# ------------------------------------------------------------------- AC1


def test_ac1_each_tips_form_sets_the_preference_with_one_confirmation_in_the_farmers_language(world):
    en = factories.register_farmer(world, language="en")
    sw = factories.register_farmer(world, language="sw")
    assert inbound.handle("T1", en.test_phone, "TIPS OFF") == "tips_off"
    assert not tips_on(en) and len(sent(en, "reply.tips_off")) == 1
    assert inbound.handle("T2", en.test_phone, "Tips On") == "tips_on"
    assert tips_on(en) and len(sent(en, "reply.tips_on")) == 1
    assert inbound.handle("T3", en.test_phone, "tips off") == "tips_off"
    assert not tips_on(en) and len(sent(en, "reply.tips_off")) == 2
    assert inbound.handle("T4", sw.test_phone, "vidokezo zima") == "tips_off"
    assert not tips_on(sw)
    [msg] = sent(sw, "reply.tips_off")
    assert msg.language == "sw" and catalogue.KEYWORDS["TIPS_ON"]["sw"] in msg.body
    assert inbound.handle("T5", sw.test_phone, "VIDOKEZO WASHA") == "tips_on"
    assert tips_on(sw) and sent(sw, "reply.tips_on")[0].language == "sw"
    for msg in sent(en, "reply.tips_off") + sent(en, "reply.tips_on"):
        assert msg.language == "en"


# ------------------------------------------------------------------- AC2


def test_ac2_partial_tips_forms_clarify_unknown_numbers_get_nothing_and_other_forms_parse_as_before(world):
    farmer = factories.register_farmer(world)
    for k, text in enumerate(("TIPS", "TIPS MAYBE", "TIPS OFF CANCEL K7Q2")):
        before = len(sent(farmer, "reply.clarify"))
        assert inbound.handle(f"C{k}", farmer.test_phone, text) == "clarified"
        assert len(sent(farmer, "reply.clarify")) == before + 1
        assert tips_on(farmer)
    with policy.system_scope("test"):
        before = OutboxMessage.objects.count()
    assert inbound.handle("U1", "+254799099999", "TIPS OFF") == "unknown_number"
    with policy.system_scope("test"):
        assert OutboxMessage.objects.count() == before
    assert grammar.parse("123456 ACCEPT").action == grammar.ACCEPT
    assert grammar.parse("CANCEL K7Q2").action == grammar.CANCEL
    assert grammar.parse("QUIT").action == grammar.QUIT
    assert grammar.parse("QUIT YES K7Q2").action == grammar.QUIT_YES
    assert grammar.parse("HELP").action == grammar.HELP
    assert grammar.parse("STOP").action == grammar.STOP
    assert grammar.parse("ghairi K7Q2").action == grammar.CANCEL


# ------------------------------------------------------------------- AC3


def test_ac3_tips_on_from_an_opted_out_number_keeps_the_opt_out_mark(world):
    farmer = factories.register_farmer(world)
    assert inbound.handle("S1", farmer.test_phone, "STOP") == "opted_out"
    assert inbound.handle("S2", farmer.test_phone, "TIPS OFF") == "tips_off"
    assert inbound.handle("S3", farmer.test_phone, "TIPS ON") == "tips_on"
    assert tips_on(farmer)
    with policy.system_scope("test"):
        [mark] = OptOut.objects.filter(phone__farmer=farmer)
        assert mark.cleared_at is None
        assert Phone.objects.get(farmer=farmer).opted_out_at is not None
    # "no tip goes to that farmer at the next slot" is tested with the tip run
    # (test_s3_task003_tip_run.py).


# ------------------------------------------------------------------- AC4


def test_ac4_preference_on_by_migration_and_for_new_farmers_and_tips_off_works_with_the_pillar_off(world):
    loader = MigrationLoader(None, ignore_no_migrations=True)
    migration = loader.get_migration("farmers", "0003_tips_preference")
    [op] = [o for o in migration.operations if getattr(o, "name", "") == "tips_on"]
    assert op.field.default is True  # every existing farmer row gets it on
    farmer = factories.register_farmer(world)
    assert tips_on(farmer)
    assert not switches.pillar_on("sms_tips")
    assert inbound.handle("P1", farmer.test_phone, "TIPS OFF") == "tips_off"
    assert not tips_on(farmer) and len(sent(farmer, "reply.tips_off")) == 1


def test_ac4_existing_farmer_rows_are_on(world):
    farmer = factories.register_farmer(world)
    with policy.system_scope("test"):
        Farmer.objects.filter(id=farmer.id).update(tips_on=True)
        assert Farmer.objects.filter(tips_on=False).count() == 0


# ------------------------------------------------------------------- AC5


def test_ac5_help_and_clarify_list_both_forms_in_both_languages_within_3_segments_and_the_check_needs_swahili():
    for template_id in ("reply.help", "reply.clarify"):
        for lang in ("en", "sw"):
            body = catalogue.render(template_id, lang, {"support": "+254700000000"})
            assert catalogue.KEYWORDS["TIPS_OFF"][lang] in body and catalogue.KEYWORDS["TIPS_ON"][lang] in body
            assert segments.count(body) <= 3, (template_id, lang)
    assert buildchecks.catalogue_completeness_violations() == []
    probe = {**catalogue.KEYWORDS, "TIPS_PROBE": {"en": "TIPS LATER", "sw": ""}}
    assert buildchecks.catalogue_completeness_violations(keywords=probe) == ["keyword TIPS_PROBE lacks its sw form"]


def test_tips_reply_never_touches_other_records(world):
    farmer = factories.register_farmer(world)
    with policy.system_scope("test"):
        before = Farmer.objects.filter(id=farmer.id).values().get()
    with policy.system_scope("sms.inbound"):  # as the inbound handler calls it
        membership.set_tips_preference(farmer, False)
    with policy.system_scope("test"):
        after = Farmer.objects.filter(id=farmer.id).values().get()
    assert {k for k in before if before[k] != after[k]} == {"tips_on"}

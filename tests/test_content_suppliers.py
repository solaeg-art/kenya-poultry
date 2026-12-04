"""T-003 AC3: the supplier check and the supplier-name list on the
approval page. Synthetic data only (CON-004): the eight parties are the
packet's made-up names, made with the existing test factories and
adjusted by setting fields directly on the created rows (the task
record's CON-004 note; no helper is changed).

The page lists the names of the six checked parties and no others; the
check refuses the stated items naming the field only, and allows the
stated ones; after each attempt no content table holds any supplier name
beyond what komy typed into the item itself (the typed title and text
are the content under check; the approval process must add no name
anywhere — not in an approval record, a withdrawal record, an event, or
any other item field).
"""
import re

import pytest
from django.test import Client

from apps.content import approval, services
from apps.content.models import ItemApproval, ItemWithdrawal, WrittenItem
from apps.core import clock
from apps.core.models import EventLog
from apps.parties.models import Party, RoleAssignment
from tests.test_content_backoffice import _item, komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

# The four confirmations, as posted from the approval page's checkboxes
# (same shape as tests/test_content_approval.py; kept here so the two
# test files stay independently readable).
CONFIRMATIONS = {"rule_applied": "yes", "no_building": "yes", "no_supplier": "yes", "people_agreed": "yes"}


def _fingerprint(body):
    found = re.search(r'<input type="hidden" name="fingerprint" value="([0-9a-f]{64})"', body)
    assert found, body
    return found.group(1)


def make_ac3_parties(komy):
    """The eight made-up parties of AC3, in the packet's order. States the
    factories do not make (a tombstoned party with an empty contact name,
    a switched-off supplier role, a suspension, an ended party) are set
    directly on the created rows."""
    from tests import factories

    def named(party, **fields):
        Party.objects.filter(id=party.id).update(**fields)
        party.refresh_from_db()
        return party

    testa = named(factories.make_party(komy, "supplier", ["supplier"]),
                  organisation="Testa Feeds Ltd", contact_name="Fixture Contact One")
    mfanoshop = named(factories.make_party(komy, "agrovet", ["supplier"]),
                      organisation="Mfanoshop", contact_name="Fixture Contact Two")
    suspendo = named(factories.make_party(komy, "supplier", ["supplier"]),
                     organisation="Suspendo Feeds", contact_name="Fixture Contact Three",
                     suspended_at=clock.now())
    pausedrole = named(factories.make_party(komy, "helper", ["helper"]),
                       organisation="Pausedrole Hatchery", contact_name="Fixture Contact Four")
    RoleAssignment.objects.create(party=pausedrole, role="supplier", active=False)
    kindonly = named(factories.make_party(komy, "supplier", []),
                     organisation="Kindonly Supplies", contact_name="Fixture Contact Five")
    tombfixture = named(factories.make_party(komy, "supplier", ["supplier"]),
                        organisation="Tombfixture Feeds", contact_name="", tombstoned_at=clock.now())
    oldfixture = named(factories.make_party(komy, "supplier", ["supplier"]),
                       organisation="Oldfixture Chicks", contact_name="Fixture Contact Six",
                       ended_at=clock.now())
    helperfixture = named(factories.make_party(komy, "helper", ["helper"]),
                          organisation="Helperfixture Group", contact_name="Fixture Contact Seven")
    return [testa, mfanoshop, suspendo, pausedrole, kindonly, tombfixture, oldfixture, helperfixture]


LISTED_NAMES = ("Testa Feeds Ltd", "Fixture Contact One", "Mfanoshop", "Fixture Contact Two",
                "Suspendo Feeds", "Fixture Contact Three", "Pausedrole Hatchery", "Fixture Contact Four",
                "Kindonly Supplies", "Fixture Contact Five", "Tombfixture Feeds")
UNLISTED_NAMES = ("Oldfixture Chicks", "Fixture Contact Six", "Helperfixture Group", "Fixture Contact Seven")


def test_ac3_the_approval_page_lists_the_checked_names_and_no_others(komy, client):
    make_ac3_parties(komy)
    item = _item(komy)
    c = komy_client(client, komy)
    body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    for name in LISTED_NAMES:
        assert name in body, name
    for name in UNLISTED_NAMES:
        assert name not in body, name
    # No empty name: the names service returns no blank entry, and the
    # page renders no empty list item.
    names = approval.supplier_names()
    assert all(name.strip() for name in names)
    assert "<li></li>" not in body


def _refuse_via_page(c, item, expected_label):
    body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    response = c.post(f"/komy/content/{item.id}/approve/", {**CONFIRMATIONS, "fingerprint": _fingerprint(body)})
    assert response.status_code == 200
    text = response.content.decode()
    assert "names a supplier who is in group buying" in text
    assert expected_label in text
    assert ItemApproval.objects.count() == 0
    assert services.published_item(item.id) is None
    assert EventLog.objects.filter(action="content.approved").count() == 0


def test_ac3_items_naming_a_listed_supplier_are_refused_naming_the_field(komy, client):
    make_ac3_parties(komy)
    c = komy_client(client, komy)
    cases = [
        (_item(komy, text_en="We buy from testa feeds ltd every week."), "English text"),
        (_item(komy, title_sw="FIXTURE CONTACT ONE anapendekeza"), "Swahili title"),
        (_item(komy, text_en="See [the shop](https://mfanoshop.example/feed) today."), "English text"),
        (_item(komy, text_sw="Suspendo Feeds ni supplier."), "Swahili text"),
        (_item(komy, text_en="Pausedrole Hatchery has paused its role."), "English text"),
        (_item(komy, text_sw="Kindonly Supplies iko karibu."), "Swahili text"),
        (_item(komy, text_en="Tombfixture Feeds is a tombstone."), "English text"),
    ]
    for item, label in cases:
        _refuse_via_page(c, item, label)


def test_ac3_the_refusal_reason_never_names_the_supplier(komy):
    """The reason names the field only, never the supplier name matched
    (the page itself lists the names; the reason must not)."""
    make_ac3_parties(komy)
    item = _item(komy, text_en="We buy from testa feeds ltd every week.")
    with pytest.raises(approval.ApprovalRefused) as refused:
        approval.approve(komy, item.id, rule_confirmed=True, no_building_measurements=True,
                         no_group_buying_supplier=True, people_agreed=True, fingerprint=item.fingerprint)
    message = str(refused.value)
    for name in ("Testa Feeds Ltd", "testa feeds ltd", "Fixture Contact One", "Mfanoshop",
                 "Suspendo Feeds", "Pausedrole Hatchery", "Kindonly Supplies", "Tombfixture Feeds"):
        assert name not in message, name
    assert "English text" in message


def test_ac3_items_naming_unchecked_parties_can_be_approved(komy):
    make_ac3_parties(komy)
    for text in ("Oldfixture Chicks sells chicks.", "Helperfixture Group meets on Tuesday."):
        item = _item(komy, text_en=text)
        approval.approve(komy, item.id, rule_confirmed=True, no_building_measurements=True,
                         no_group_buying_supplier=True, people_agreed=True, fingerprint=item.fingerprint)
        assert ItemApproval.objects.filter(item=item, cleared=False).exists(), text
        assert services.published_item(item.id) is not None, text


def test_ac3_an_empty_contact_name_causes_no_refusal(komy):
    """An ordinary item checked while Tombfixture Feeds has an empty
    contact name: the empty name is skipped and never matches."""
    make_ac3_parties(komy)
    assert Party.objects.get(organisation="Tombfixture Feeds").contact_name == ""
    item = _item(komy)
    approval.approve(komy, item.id, rule_confirmed=True, no_building_measurements=True,
                     no_group_buying_supplier=True, people_agreed=True, fingerprint=item.fingerprint)
    assert services.published_item(item.id) is not None


def test_ac3_no_attempt_stores_a_supplier_name_in_any_content_table(komy, client):
    """After a refused and an allowed attempt, no supplier name is stored
    beyond the text komy typed: not in an approval record, a withdrawal
    record, an event, or any item field the approval process writes."""
    make_ac3_parties(komy)
    c = komy_client(client, komy)
    refused = _item(komy, text_en="We buy from testa feeds ltd every week.")
    _refuse_via_page(c, refused, "English text")
    allowed = _item(komy, text_en="Ordinary fixture text.")
    approval.approve(komy, allowed.id, rule_confirmed=True, no_building_measurements=True,
                     no_group_buying_supplier=True, people_agreed=True, fingerprint=allowed.fingerprint)
    names = [name.lower() for name in LISTED_NAMES + UNLISTED_NAMES]
    for item in WrittenItem.objects.all():
        # The typed title and text are the content under check; the fields
        # the approval process writes or reads must hold no name.
        stored = f"{item.fingerprint} {item.author_account_id} {item.kind} {item.placement}".lower()
        for name in names:
            assert name not in stored, (item.id, name)
    for record in ItemApproval.objects.all():
        stored = f"{record.fingerprint} {record.approved_by_account_id}".lower()
        for name in names:
            assert name not in stored, (record.id, name)
    for record in ItemWithdrawal.objects.all():
        stored = f"{record.withdrawn_by_account_id}".lower()
        for name in names:
            assert name not in stored, (record.id, name)
    for event in EventLog.objects.filter(action__startswith="content."):
        stored = f"{event.subject} {event.record_type} {event.record_id} {event.detail}".lower()
        for name in names:
            assert name not in stored, (event.id, name)

"""T-003: komy approves an item against the rules, and withdraws it
(packet TASK-003). Synthetic data only (CON-004): accounts come from the
existing test factories, items and texts are clearly synthetic.

AC1: the four confirmations are all needed; the approval record holds
them, the fingerprint, the time and komy's account id, with one event
holding record ids only. AC2: the both-languages rule. AC4: the page
weight limit. AC5: fingerprint binding, edit clears approval (including
edit-and-revert), idempotence. AC6: withdrawal and the access matrix for
the approval page, approve and withdraw. AC7: the approval page content.
Plus the published-only queries (the reader half of AC5(b) and AC6, see
the task record's Decisions log) and the edit-and-revert constraint.

The test clock is frozen, so events share a timestamp: events are
selected by action and counted exactly, never ordered by time. Form
state is asserted on the rendered markup: the test client applies no
browser defaults, so the checkboxes must be unchecked and the carried
fingerprint present on the page itself.
"""
import re

import pytest
from django.test import Client

from apps.academy.services import CONTENT_RULE
from apps.content import approval, services
from apps.content.models import ItemApproval, ItemWithdrawal, WrittenItem
from apps.core.models import AccessLog, EventLog
from apps.parties.models import Account
from tests.test_content_backoffice import _item, _sign_in, komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

# The four confirmations, as posted from the approval page's checkboxes.
CONFIRMATIONS = {"rule_applied": "yes", "no_building": "yes", "no_supplier": "yes", "people_agreed": "yes"}


def _fingerprint(body):
    """The fingerprint the approval page carries in its hidden field."""
    found = re.search(r'<input type="hidden" name="fingerprint" value="([0-9a-f]{64})"', body)
    assert found, body
    return found.group(1)


def _open_approval_page(c, item):
    body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    return body, _fingerprint(body)


def _approve(c, item, fingerprint, **omit):
    """POST the approve action with all four confirmations, minus the
    ones named in omit."""
    data = {**CONFIRMATIONS, "fingerprint": fingerprint}
    for name in omit:
        data.pop(name, None)
    return c.post(f"/komy/content/{item.id}/approve/", data)


def _raw_item(komy, **overrides):
    """A written item row made directly, for states the create service
    refuses (an empty title or text). The fingerprint is computed the
    same way the services compute it."""
    fields = dict(placement="blog", title_en="Fixture article one", title_sw="Nakala ya jaribio",
                  text_en="Fixture text.", text_sw="Maandishi ya jaribio.")
    fields.update(overrides)
    return WrittenItem.objects.create(
        kind=WrittenItem.KIND_WRITTEN,
        fingerprint=services.fingerprint(WrittenItem.KIND_WRITTEN, fields["placement"], fields["title_en"],
                                         fields["title_sw"], fields["text_en"], fields["text_sw"]),
        author_account_id=komy.account_id,
        **fields,
    )


# ------------------------------------------------------------------- AC1


def test_ac1_four_confirmations_are_all_needed_and_the_record_holds_them(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    for missing in CONFIRMATIONS:
        response = _approve(c, item, fp, **{missing: None})
        assert response.status_code == 200, missing
        assert "Tick all four confirmations" in response.content.decode(), missing
        assert ItemApproval.objects.count() == 0, missing
        assert services.published_item(item.id) is None, missing
        assert EventLog.objects.filter(action="content.approved").count() == 0, missing
    assert _approve(c, item, fp).status_code == 302
    records = list(ItemApproval.objects.all())
    assert len(records) == 1
    record = records[0]
    assert record.item_id == item.id
    assert record.rule_confirmed and record.no_building_measurements \
        and record.no_group_buying_supplier and record.people_agreed
    assert record.fingerprint == item.fingerprint
    assert record.approved_at is not None
    assert record.approved_by_account_id == world.komy.account_id
    # Exactly one event, holding record ids only: no text, no confirmation
    # wording (the clock is frozen, so events are selected by action).
    events = list(EventLog.objects.filter(action="content.approved"))
    assert len(events) == 1
    event = events[0]
    assert event.record_type == "content.writtenitem" and event.record_id == str(item.id)
    assert event.actor_id == world.komy.account_id and event.role == "komy"
    assert event.detail == {}
    # Approval publishes at once (DEC-011): the published-only query finds it.
    assert services.published_item(item.id).id == item.id


# ------------------------------------------------------------------- AC2


@pytest.mark.parametrize("field,label", [
    ("title_sw", "Swahili title"),
    ("text_sw", "Swahili text"),
    ("title_en", "English title"),
    ("text_en", "English text"),
])
def test_ac2_an_empty_part_is_refused_naming_the_missing_part(world, client, field, label):
    item = _raw_item(world.komy, **{field: ""})
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    response = _approve(c, item, fp)
    assert response.status_code == 200
    assert f"The {label} is missing." in response.content.decode()
    assert ItemApproval.objects.count() == 0
    assert services.published_item(item.id) is None


def test_ac2_all_four_parts_present_is_approved(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    assert _approve(c, item, fp).status_code == 302
    assert ItemApproval.objects.count() == 1
    assert services.published_item(item.id) is not None


# ------------------------------------------------------------------- AC4


def test_ac4_an_over_limit_swahili_page_is_refused_showing_the_size_per_language(world, client):
    item = _item(world.komy, text_sw="Nakala ya jaribio. " * 6000)
    weights = approval.page_weights(item)
    assert weights["sw"] > approval.PAGE_WEIGHT_LIMIT
    assert weights["en"] <= approval.PAGE_WEIGHT_LIMIT
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    response = _approve(c, item, fp)
    assert response.status_code == 200
    text = response.content.decode()
    assert f"The Swahili page is {weights['sw']} bytes" in text
    assert f"the English page is {weights['en']} bytes" in text
    assert f"the limit is {approval.PAGE_WEIGHT_LIMIT} bytes per language page" in text
    assert ItemApproval.objects.count() == 0
    assert services.published_item(item.id) is None
    assert EventLog.objects.filter(action="content.approved").count() == 0


def test_ac4_pages_under_the_limit_in_both_languages_are_approved(world, client):
    item = _item(world.komy)
    weights = approval.page_weights(item)
    assert weights["sw"] <= approval.PAGE_WEIGHT_LIMIT and weights["en"] <= approval.PAGE_WEIGHT_LIMIT
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    assert _approve(c, item, fp).status_code == 302
    assert ItemApproval.objects.count() == 1
    assert services.published_item(item.id) is not None


# ------------------------------------------------------------------- AC5


def test_ac5a_approval_from_a_stale_page_is_refused_as_changed(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    # A second session edits the item after komy opened the page.
    services.edit_item(world.komy, item.id, placement="blog", title_en=item.title_en,
                       title_sw=item.title_sw, text_en=item.text_en + " More.",
                       text_sw=item.text_sw)
    response = _approve(c, item, fp)
    assert response.status_code == 200
    assert "changed since you opened it" in response.content.decode()
    assert ItemApproval.objects.count() == 0
    assert services.published_item(item.id) is None
    assert EventLog.objects.filter(action="content.approved").count() == 0


def test_ac5b_each_change_leaves_the_published_queries_until_approved_again(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)

    def approve_again():
        body, fp = _open_approval_page(c, item)
        assert _approve(c, item, fp).status_code == 302

    approve_again()
    assert services.published_items("blog").filter(id=item.id).exists()
    current = {"placement": "blog", "title_en": item.title_en, "title_sw": item.title_sw,
               "text_en": item.text_en, "text_sw": item.text_sw}
    for change in ({"text_sw": current["text_sw"] + " Zaidi."},
                   {"title_en": "Fixture article one (changed)"},
                   {"placement": "academy"}):
        current.update(change)
        services.edit_item(world.komy, item.id, **current)
        # Absent from the published-only list for the old and the new
        # placement, and the by-id query finds nothing, until approved
        # again (the reader half, see the task record's Decisions log).
        assert services.published_item(item.id) is None, change
        assert not services.published_items("blog").filter(id=item.id).exists(), change
        assert not services.published_items("academy").filter(id=item.id).exists(), change
        approve_again()
        assert services.published_item(item.id) is not None, change
        assert services.published_items(current["placement"]).filter(id=item.id).exists(), change
    # After the placement change it is published in the academy only.
    assert not services.published_items("blog").filter(id=item.id).exists()
    assert services.published_items("academy").filter(id=item.id).exists()


def test_ac5c_the_same_approval_posted_twice_leaves_one_record(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    assert _approve(c, item, fp).status_code == 302
    assert _approve(c, item, fp).status_code == 302
    assert ItemApproval.objects.count() == 1
    assert EventLog.objects.filter(action="content.approved").count() == 1


def test_an_edit_back_to_approved_text_does_not_republish(world, client):
    """The edit-and-revert constraint: an old approval must not publish
    the item again, even when the fingerprint matches it once more."""
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    assert _approve(c, item, fp).status_code == 302
    assert services.published_item(item.id) is not None
    services.edit_item(world.komy, item.id, placement="blog", title_en=item.title_en,
                       title_sw=item.title_sw, text_en=item.text_en, text_sw=item.text_sw + " Zaidi.")
    assert services.published_item(item.id) is None
    # Back to the exact text that was approved: the fingerprint matches
    # the cleared approval again, but the item stays unpublished.
    services.edit_item(world.komy, item.id, placement="blog", title_en=item.title_en,
                       title_sw=item.title_sw, text_en=item.text_en, text_sw=item.text_sw)
    item.refresh_from_db()
    assert item.fingerprint == fp
    assert ItemApproval.objects.filter(item=item, cleared=True, fingerprint=fp).exists()
    assert services.published_item(item.id) is None
    assert not services.published_items("blog").filter(id=item.id).exists()


# ------------------------------------------------- the published-only queries


def test_the_published_only_queries_exclude_drafts_and_unknown_ids(world):
    draft = _item(world.komy)
    assert services.published_item(draft.id) is None
    assert services.published_items("blog").count() == 0
    assert services.published_items("academy").count() == 0
    assert services.published_item("00000000-0000-0000-0000-000000000000") is None


# ------------------------------------------------------------------- AC6


def test_ac6_komy_withdraws_a_published_item(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    assert _approve(c, item, fp).status_code == 302
    assert services.published_item(item.id) is not None
    assert c.post(f"/komy/content/{item.id}/withdraw/").status_code == 302
    # The very next calls reflect the withdrawal, with no cache.
    assert services.published_item(item.id) is None
    assert not services.published_items("blog").filter(id=item.id).exists()
    # It stays in the content back office, marked withdrawn.
    assert WrittenItem.objects.filter(id=item.id).exists()
    assert "withdrawn" in c.get("/komy/content/").content.decode()
    # One event, holding record ids only.
    events = list(EventLog.objects.filter(action="content.withdrawn"))
    assert len(events) == 1
    assert events[0].record_type == "content.writtenitem" and events[0].record_id == str(item.id)
    assert events[0].actor_id == world.komy.account_id and events[0].detail == {}
    withdrawal = ItemWithdrawal.objects.get(item=item)
    assert withdrawal.withdrawn_by_account_id == world.komy.account_id
    assert withdrawal.withdrawn_at is not None
    # The approval page shows the item as withdrawn, with no approve or
    # withdraw action left (owner's answer to open question 2).
    page_body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    assert "This item was withdrawn" in page_body
    assert 'name="rule_applied"' not in page_body and "Approve</button>" not in page_body
    assert "/withdraw/" not in page_body


def test_ac6_a_second_withdraw_does_nothing_and_writes_no_second_event(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, item)
    _approve(c, item, fp)
    assert c.post(f"/komy/content/{item.id}/withdraw/").status_code == 302
    assert c.post(f"/komy/content/{item.id}/withdraw/").status_code == 302
    assert ItemWithdrawal.objects.count() == 1
    assert EventLog.objects.filter(action="content.withdrawn").count() == 1


def test_ac6_withdrawing_an_item_that_is_not_public_is_refused_and_changes_nothing(world, client):
    item = _item(world.komy)  # a draft: never approved
    c = komy_client(client, world.komy)
    assert c.post(f"/komy/content/{item.id}/withdraw/").status_code == 302
    assert "Only an item that is public now can be withdrawn." in \
        c.get(f"/komy/content/{item.id}/approve/").content.decode()
    assert ItemWithdrawal.objects.count() == 0
    assert EventLog.objects.filter(action="content.withdrawn").count() == 0
    assert services.published_item(item.id) is None


def test_ac6_the_approval_page_approve_and_withdraw_are_komy_only(world, client):
    draft = _item(world.komy)
    published = _item(world.komy, title_en="Fixture article two", title_sw="Nakala ya jaribio mbili",
                      text_en="Fixture text two.", text_sw="Maandishi ya jaribio mawili.")
    c = komy_client(client, world.komy)
    body, fp = _open_approval_page(c, published)
    assert _approve(c, published, fp).status_code == 302
    assert services.published_item(published.id) is not None
    addresses = [f"/komy/content/{draft.id}/approve/", f"/komy/content/{published.id}/approve/",
                 f"/komy/content/{published.id}/withdraw/"]
    payload = {**CONFIRMATIONS, "fingerprint": fp}
    before_events = EventLog.objects.filter(action__startswith="content.").count()
    before_approvals = ItemApproval.objects.count()
    before_withdrawals = ItemWithdrawal.objects.count()

    # (a) no session: sent to sign in.
    anon = Client()
    for address in addresses:
        got = anon.get(address)
        assert got.status_code == 302 and got.url == "/signin/", address
        posted = anon.post(address, payload)
        assert posted.status_code == 302 and posted.url == "/signin/", address

    # (b) helper, supplier and pickup agrovet: refused the way existing
    # komy back-office pages refuse other roles, each refusal in the
    # access log through the policy module.
    for party, role in [(world.helper, "helper"), (world.supplier1, "supplier"), (world.agrovet1, "pickup")]:
        rc = _sign_in(Client(), Account.objects.get(party=party), role)
        logged_for_role = AccessLog.objects.filter(outcome="refused", role=role).count()
        for address in addresses:
            assert rc.get(address).status_code == 403, (role, address)
            assert rc.post(address, payload).status_code == 403, (role, address)
        # Selected by role, not by time: the frozen test clock gives every
        # row the same timestamp, so no ordering by time.
        rows = AccessLog.objects.filter(outcome="refused", role=role)
        assert rows.count() == logged_for_role + 2 * len(addresses), role
        assert all(row.actor_id for row in rows), role

    # (c) komy before the authenticator step: no access.
    partial = Client()
    _sign_in(partial, Account.objects.get(id=world.komy.account_id), "komy")
    for address in addresses:
        got = partial.get(address)
        assert got.status_code == 302 and got.url == "/komy/otp/", address
        assert partial.post(address, payload).status_code == 302, address

    # In every case nothing was approved, withdrawn or published, no
    # approval record or content event was added (the sign-in flow writes
    # its own session events), and the published queries answer as before
    # the attempt.
    assert ItemApproval.objects.count() == before_approvals
    assert ItemWithdrawal.objects.count() == before_withdrawals
    assert EventLog.objects.filter(action__startswith="content.").count() == before_events
    assert services.published_item(published.id) is not None
    assert services.published_item(draft.id) is None


# ------------------------------------------------------------------- AC7


def test_ac7_the_approval_page_shows_the_rule_limits_names_weights_and_both_pages(komy, client):
    from tests.test_content_suppliers import make_ac3_parties

    make_ac3_parties(komy)
    item = _item(komy, text_en="Fixture text.\n- a bullet", text_sw="Maandishi ya jaribio.")
    c = komy_client(client, komy)
    body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    # The existing content rule, character for character.
    assert CONTENT_RULE in body
    # The two limits, each naming its whole limit.
    assert "building measurements" in body and "building specifications" in body
    assert "group-buying suppliers" in body and "video" in body
    # The current supplier names (AC3 parties): the six checked parties'
    # names, and none of the two unchecked ones.
    for name in ("Testa Feeds Ltd", "Fixture Contact One", "Mfanoshop", "Suspendo Feeds",
                 "Pausedrole Hatchery", "Kindonly Supplies", "Tombfixture Feeds"):
        assert name in body, name
    assert "Oldfixture Chicks" not in body and "Helperfixture Group" not in body
    # The page weight per language.
    weights = approval.page_weights(item)
    assert f"English page: {weights['en']} bytes" in body
    assert f"Swahili page: {weights['sw']} bytes" in body
    # The rendered page in both languages (renderer output marked safe).
    assert "<p>Fixture text.</p>" in body and "<ul><li>a bullet</li></ul>" in body
    assert "<p>Maandishi ya jaribio.</p>" in body
    assert "Fixture article one" in body and "Nakala ya jaribio" in body
    # The four checkboxes, unchecked on the rendered markup (the test
    # client applies no browser defaults), and the carried fingerprint.
    for name in CONFIRMATIONS:
        assert f'<input type="checkbox" name="{name}" value="yes">' in body, name
    assert "checked" not in body
    assert f'value="{item.fingerprint}"' in body

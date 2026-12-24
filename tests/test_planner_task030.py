"""TASK-030 (T-051, I-002 SLICE-010): the plan page says what we keep, the farmer
can delete his plan at once, and links behave on step 2 plans as before.

AC1 (VER-006): "What we keep" on step 1 and step 2 pages, in both languages, and on the help view.
AC2 (VER-006): "Delete my plan now" asks, then deletes at once; a running Confirm is discarded; the
step 2 count stays; the hourly sweep on a moved clock.
AC3 (VER-004): the last visit on step 2 plans; the private link wraps at 360 pixels (the CSS rule;
the browser measurement is folded into the one house-view browser test).
AC4 (VER-201): no token, no answer and no request object in any log or error email.
AC5 (VER-026): the county note and no siting distance over the whole finished step 2 page.
Made-up data only (CON-004); no network, no key.
"""
import contextlib
import datetime as dt
import html
import io
import logging
import re
import secrets
from pathlib import Path

import pytest
from django.core import mail
from django.test import Client

from apps.core import clock, policy
from apps.planner import check, jobs, logs, plans, standin, views, wording
from apps.planner.models import (Arrangement, InvalidInputCount, OutcomeCount, Plan, PlanTimeBucket,
                                 Step2Count)
from tests.planner_plan_fixtures import BASE, case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "sw")
ADMIN_ADDRESS = "farm-test@example.invalid"
# step 2 pages of the confirmed fixtures: the five T-049's scan uses, a land-short case 3 plan
# (the land is too small for the birds asked) and the large flock
CONFIRMED = ("fr002_example", "broilers_only", "kienyeji_only", "three_types", "small_flock",
             "land_too_small", "wide_house")
ADDRESSES = ("/planner/{lang}/confirm/", "/planner/{lang}/delete/", "/planner/{lang}/delete/confirm/")


def _to_head(django_db_blocker):
    from django.core.management import call_command
    with django_db_blocker.unblock():
        for alias in ("default", "planner"):
            call_command("migrate", database=alias, verbosity=0, interactive=False)


@pytest.fixture(scope="module", autouse=True)
def at_head(django_db_setup, django_db_blocker, request):
    """Both databases at the head before this module runs, and again when it ends (as the
    TASK-027 module does), so a database left behind by the upgrade test is never met here."""
    _to_head(django_db_blocker)
    request.addfinalizer(lambda: _to_head(django_db_blocker))


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    clock.reset()
    _wipe()
    yield
    clock.reset()
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()
    Step2Count.objects.all().delete()
    Arrangement.objects.all().delete()


# ------------------------------------------------------------- helpers

def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _post(lang, name, token, **extra):
    response = Client(**extra).post(f"/planner/{lang}/{name}/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def _submit(lang="en", values=None):
    token = _token(lang)
    response = Client().post(f"/planner/{lang}/submit/", {**(values or BASE), "form_token": token})
    assert response.status_code == 200
    return token, response.content.decode()


def _step2(lang="en", values=None):
    token, _ = _submit(lang, values)
    page = _post(lang, "confirm", token)
    assert _row(token).state == Plan.STATE_STEP2
    return token, page


def _make(kind, lang="en", values=None):
    return _step2(lang, values) if kind == "step2" else _submit(lang, values)


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _row(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.get(token_hash=plans.token_hash(token))


def _exists(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.filter(token_hash=plans.token_hash(token)).exists()


def _rows():
    with policy.system_scope("planner test: counting rows"):
        return Plan.objects.count()


def _expired_page():
    return Client().post("/planner/en/nowhere/").content.decode()


def _busy(page, lang="en"):
    return wording.text("message_busy", lang) in _plain(page)


def _is_expired(page):
    return page == _expired_page()


def _counts():
    return [list(model.objects.order_by("pk").values())
            for model in (OutcomeCount, InvalidInputCount, Step2Count, PlanTimeBucket)]


def _step2_total():
    return sum(Step2Count.objects.values_list("count", flat=True))


def _date_text(day, lang):
    return f"{day.day} {wording.text('month_' + str(day.month), lang)} {day.year}"


def _keep_lines(lang, due, arrangement=Arrangement.STANDARD):
    return [wording.text("keep.heading", lang),
            wording.text("keep.answers", lang),
            wording.text("keep.due", lang).replace("[date]", due),
            wording.text("notice_no_copy", lang),
            wording.text(wording.ANTHROPIC_SENTENCE_KEY[arrangement], lang),
            wording.text("notice_privacy_contact", lang)]


def _without_help(page, lang):
    note = f'<p class="note">{wording.text("help_note", lang)}</p>'
    assert note in page
    return page.replace(note, "")


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("kind", ["step1", "step2"])
@pytest.mark.parametrize("lang", LANGS)
def test_ac1_what_we_keep_is_on_the_plan_page_with_every_line_and_the_date(kind, lang):
    clock.set(clock.eat(2026, 3, 31, 23, 30))      # a day boundary in East Africa time
    token, page = _make(kind, lang)
    due = _date_text(clock.eat(2026, 3, 31).date() + plans.KEEP_FOR, lang)
    assert due == _date_text(clock.eat(2026, 4, 30).date(), lang)
    text = _plain(page)
    last = -1
    for line in _keep_lines(lang, due):
        found = text.index(line)
        assert found > last, line
        last = found
    # the typed budget is among the answers kept: the line names them and the page shows his own figure
    assert f"{int(BASE['budget']):,}" in text
    # after the notes, before the private link line
    assert text.index(wording.text("step1_notes_heading", lang)) < text.index(
        wording.text("keep.heading", lang)) < text.index(wording.text("plan_link_line", lang))
    assert _row(token).last_visit == clock.now()


@pytest.mark.parametrize("kind", ["step1", "step2"])
def test_ac1_the_due_date_is_the_last_visit_as_stored_after_the_visit_moved_plus_30_days(kind):
    clock.set(clock.eat(2026, 3, 1, 9, 0))
    token, page = _make(kind)
    assert _date_text(clock.eat(2026, 3, 31).date(), "en") in _plain(page)
    clock.advance(days=5, hours=20)                # 7 March, 5 am the next day: a new East Africa day
    helped = _post("en", "help", token)
    assert _date_text(clock.eat(2026, 3, 31).date(), "en") in _plain(helped)      # help moves nothing
    opened = _post("en", "open", token)
    expected = _row(token).last_visit.astimezone(clock.EAT).date() + plans.KEEP_FOR
    assert expected == clock.eat(2026, 4, 6).date()
    assert _date_text(expected, "en") in _plain(opened)
    assert _date_text(clock.eat(2026, 3, 31).date(), "en") not in _plain(opened)
    # the same day as the stored row on the next open, and the help view after it shows that day
    assert _plain(_post("en", "help", token)).count(_date_text(expected, "en")) == 1


@pytest.mark.parametrize("kind", ["step1", "step2"])
@pytest.mark.parametrize("lang", LANGS)
def test_ac1_open_for_help_shows_the_same_section_and_changes_nothing(kind, lang):
    clock.set(clock.eat(2026, 5, 10, 8, 0))
    token, page = _make(kind, lang)
    opened = _post(lang, "open", token)
    before = (_row(token).last_visit, _row(token).updated_at, _counts())
    clock.advance(days=3)
    helped = _post(lang, "help", token)
    assert _without_help(helped, lang) == opened
    assert (_row(token).last_visit, _row(token).updated_at, _counts()) == before
    assert f'action="/planner/{lang}/delete/"' in helped


@pytest.mark.parametrize("arrangement", [Arrangement.STANDARD, Arrangement.ZERO])
@pytest.mark.parametrize("kind", ["step1", "step2"])
def test_ac1_the_anthropic_sentence_is_the_recorded_arrangements(kind, arrangement):
    Arrangement.objects.update_or_create(id=1, defaults={"value": arrangement})
    for lang in LANGS:
        _, page = _make(kind, lang)
        text = _plain(page)
        other = Arrangement.ZERO if arrangement == Arrangement.STANDARD else Arrangement.STANDARD
        assert wording.text(wording.ANTHROPIC_SENTENCE_KEY[arrangement], lang) in text
        assert wording.text(wording.ANTHROPIC_SENTENCE_KEY[other], lang) not in text


@pytest.mark.parametrize("kind", ["step1", "step2"])
def test_ac1_the_section_adds_no_token_to_any_address_and_loads_nothing(kind):
    token, page = _make(kind)
    lowered = page.lower()
    # (the step 2 drawing's own inline pattern is the one `url(` there, and the drawing is not the section)
    for marker in ("<script", "<iframe", "<link", "@import") + (("<img", "url(",) if kind == "step1" else ()):
        assert marker not in lowered, marker
    assert len(re.findall(r"<img\b", page)) == len(re.findall(r'<img\b[^>]*?\bsrc="/planner/pic/', page))
    assert len(page.encode()) < 100 * 1024 or kind == "step2"
    addresses = re.findall(r'(?:action|href|src)="([^"]*)"', page)
    assert addresses and all(a.startswith("/planner/") for a in addresses)
    assert [a for a in addresses if token in a] == [f"/planner/en/p/{token}/"]    # only the private link
    delete = re.search(r'<form class="screen" method="post" action="/planner/en/delete/">.*?</form>',
                       page, flags=re.S)
    assert delete and f'name="form_token" value="{token}"' in delete.group(0)
    assert delete.group(0).count("<button") == 1 and wording.text("keep.delete_button", "en") in delete.group(0)


def test_ac1_every_new_line_is_in_both_languages_and_has_no_dose_or_medicine_word():
    keys = [k for k in wording.ENTRIES if k.startswith("keep.")]
    assert sorted(keys) == sorted(["keep." + n for n in (
        "heading", "answers", "due", "delete_lead", "delete_button", "confirm_heading",
        "confirm_text", "confirm_yes", "confirm_no")])
    banned = re.compile(r"\b(schedule|dose|doses|dosage|ml|mg|medicine|vaccine|kipimo|ratiba|dozi|dawa|chanjo)\b",
                        re.I)
    for key in keys:
        for lang in LANGS:
            assert wording.ENTRIES[key][lang].strip(), (key, lang)
            assert not banned.search(wording.ENTRIES[key][lang]), (key, lang)
    assert "[date]" in wording.text("keep.due", "en") and "[date]" in wording.text("keep.due", "sw")


# ------------------------------------------------------------------ AC2

@pytest.mark.parametrize("kind", ["step1", "step2"])
@pytest.mark.parametrize("lang", LANGS)
def test_ac2_delete_my_plan_now_asks_first_and_changes_nothing(kind, lang):
    token, page = _make(kind, lang)
    before = (_row(token).last_visit, _row(token).updated_at, _row(token).state, _counts())
    clock.advance(days=2)
    ask = _post(lang, "delete", token)
    assert wording.text("keep.confirm_heading", lang) in _plain(ask)
    assert wording.text("keep.confirm_text", lang) in _plain(ask)
    # the Anthropic sentence stands next to the button (ADR-009)
    assert wording.text("notice_anthropic_standard", lang) in _plain(ask)
    forms = re.findall(r"<form[^>]*>.*?</form>", ask, flags=re.S)
    assert len(forms) == 2 and ask.count("<button") == 2
    assert f'action="/planner/{lang}/delete/confirm/"' in forms[0]
    assert wording.text("keep.confirm_yes", lang) in forms[0]
    assert f'action="/planner/{lang}/open/"' in forms[1] and wording.text("keep.confirm_no", lang) in forms[1]
    assert all(f'name="form_token" value="{token}"' in f for f in forms)
    assert token not in re.sub(r'<input type="hidden" name="form_token" value="[0-9a-f]{64}">', "", ask)
    assert not re.search(r"<(script|img|iframe|link)\b|url\(|@import", ask.lower())
    assert all(a.startswith("/planner/") for a in re.findall(r'(?:action|href|src)="([^"]*)"', ask))
    assert _exists(token) and (_row(token).last_visit, _row(token).updated_at, _row(token).state,
                               _counts()) == before
    # "No, keep my plan" is a person's open: the plan comes back and the visit moves
    assert wording.text("plan_title" if kind == "step1" else "step2.title", lang) in _plain(
        _post(lang, "open", token))


@pytest.mark.parametrize("kind", ["step1", "step2"])
@pytest.mark.parametrize("lang", LANGS)
def test_ac2_confirmed_it_deletes_the_row_at_once_and_the_link_gives_only_the_expired_page(kind, lang):
    token, _ = _make(kind, lang)
    other_token, _ = _make(kind, lang)
    before = _counts()
    answer = _post(lang, "delete/confirm", token)
    assert _is_expired(answer) and wording.text("expired_title", lang) in answer
    assert not _exists(token) and _exists(other_token) and _rows() == 2 - 1
    assert _counts() == before                              # nothing counted about the farmer
    clock.advance(days=1)
    expired = _expired_page()
    assert Client().get(f"/planner/{lang}/p/{token}/").content.decode() == expired
    for name in ("open", "help", "confirm", "delete", "delete/confirm"):
        assert _post(lang, name, token) == expired, name
    assert not _exists(token) and _rows() == 1


def test_ac2_a_get_or_a_missing_or_mistyped_token_changes_nothing_and_a_running_first_attempt_is_left():
    token, _ = _make("step2")
    for name in ("delete", "delete/confirm"):
        for method in ("get", "put", "delete"):
            response = getattr(Client(), method)(f"/planner/en/{name}/")
            assert response.status_code == 200 and response.content.decode() == _expired_page()
        for bad in ("", " ", "x" * 64, token[:-1], token + "0", token.upper()):
            assert _post("en", name, bad) == _expired_page()
    assert _exists(token)
    writing = "b3" * 32                                      # a first attempt still running
    plan, created = plans.claim(writing, {"made": "up"})
    assert created
    for name in ("delete", "delete/confirm"):
        assert _busy(_post("en", name, writing))
    assert _exists(writing) and _row(writing).state == Plan.STATE_WRITING


def test_ac2_with_the_switch_off_each_new_address_answers_the_not_available_page(settings):
    token, _ = _make("step2")
    settings.PLANNER_PUBLIC = False
    not_available = Client().get("/planner/en/").content.decode()
    assert wording.text("not_available_title", "en") in not_available
    for name in ("delete", "delete/confirm"):
        for lang in LANGS:
            assert _post(lang, name, token) == not_available
            assert Client().get(f"/planner/{lang}/{name}/").content.decode() == not_available
    assert _exists(token)


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac2_a_confirm_running_when_the_plan_is_deleted_never_stores_or_shows_its_result():
    token, _ = _submit("en")
    standin.reset()
    seen = {}

    def press_delete(request):
        # the farmer deletes through the new address while Confirm waits on the stand-in
        seen["answer"] = _post("en", "delete/confirm", token)
        return standin.text("en", "step2")

    standin.script(press_delete)
    page = _post("en", "confirm", token)
    assert _is_expired(seen["answer"])
    assert _busy(page) and wording.text("step2.title", "en") not in _plain(page)
    assert not _exists(token) and not Step2Count.objects.exists()
    assert "base" not in str(page)


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_the_monthly_step_2_count_is_the_same_after_the_delete(lang):
    token, _ = _step2(lang)
    other, _ = _step2(lang)
    assert _step2_total() == 2
    before = _counts()
    _post(lang, "delete/confirm", token)
    assert not _exists(token) and _counts() == before
    _post(lang, "delete/confirm", other)
    assert _rows() == 0 and _step2_total() == 2 and _counts() == before


def test_ac2_the_hourly_sweep_removes_step_2_plans_30_days_after_the_last_visit_and_none_later_than_31():
    clock.set(clock.eat(2026, 6, 1, 12, 0))
    old, _ = _step2("en")
    clock.advance(days=10)
    kept_alive, _ = _step2("en")
    clock.set(clock.eat(2026, 6, 1, 12, 0) + plans.KEEP_FOR - dt.timedelta(hours=1))
    assert jobs.sweep() == {"deleted": 0, "cleared": 0} and _exists(old)      # 29 days 23 hours
    clock.advance(hours=2)                                  # 30 days and 1 hour after the last visit
    assert jobs.sweep() == {"deleted": 1, "cleared": 0}
    assert not _exists(old) and _exists(kept_alive)
    # walk the clock hour by hour to 31 days after the second plan's last visit: the sweep keeps
    # none older than 30 days, so 0 plans stand more than 31 days after their last visit
    stop = _row(kept_alive).last_visit + plans.KEEP_FOR + dt.timedelta(days=1)
    while clock.now() < stop:
        clock.advance(hours=1)
        jobs.sweep()
        with policy.system_scope("planner test: nothing older than 31 days"):
            assert not Plan.objects.filter(last_visit__lt=clock.now() - plans.KEEP_FOR
                                           - dt.timedelta(hours=1)).exists()
    assert _rows() == 0
    assert _step2_total() == 2             # the count is not the plan's


# ------------------------------------------------------------------ AC3

def test_ac3_on_step_2_plans_a_persons_open_and_confirm_move_the_last_visit():
    clock.set(clock.eat(2026, 7, 1, 8, 0))
    token, _ = _step2("en")
    assert _row(token).last_visit == clock.now()
    clock.advance(days=3)
    _post("en", "open", token)
    assert _row(token).last_visit == clock.now()
    clock.advance(days=4)
    _post("en", "confirm", token)                          # Confirm on a step 2 plan shows it and counts as a visit
    assert _row(token).last_visit == clock.now()
    assert _step2_total() == 1


def test_ac3_help_a_link_preview_openings_after_deletion_and_a_restore_move_nothing():
    from apps.ledger import replay

    clock.set(clock.eat(2026, 7, 1, 8, 0))
    token, _ = _step2("en")
    moved = clock.now()
    before = _row(token)
    clock.advance(days=2)
    _post("en", "help", token)
    Client().get(f"/planner/en/p/{token}/")                # a messaging app fetching the link
    Client().head(f"/planner/en/p/{token}/")
    _post("en", "delete", token)                            # asking is not a visit
    clock.advance(days=2)
    replay.replay(restore_point=clock.now())              # a restore of a made-up backup
    after = _row(token)
    assert (after.last_visit, after.updated_at, after.state) == (moved, before.updated_at, Plan.STATE_STEP2)
    _post("en", "delete/confirm", token)
    clock.advance(days=1)
    for name in ("open", "help", "confirm"):
        _post("en", name, token)
    Client().get(f"/planner/en/p/{token}/")
    assert _rows() == 0                                     # nothing revived, nothing made


@pytest.mark.parametrize("name", ["plan", "step2"])
def test_ac3_the_private_link_wraps_in_both_templates_and_its_text_and_address_are_unchanged(name):
    source = (ROOT / "templates" / "planner" / f"{name}.html").read_text(encoding="utf-8")
    assert source.count("a.private{overflow-wrap:anywhere}") == 1
    assert source.index("a{display:block;margin:0.8rem 0}") < source.index("a.private{")
    assert source.count('<a class="private" href="{{ private_path }}">{{ private_text }}</a>') == 1
    for kind in ("step1", "step2"):
        token, page = _make(kind)
        assert f'<a class="private" href="/planner/en/p/{token}/">testserver/planner/en/p/{token}/</a>' in page


# ------------------------------------------------------------------ AC4

@contextlib.contextmanager
def _console():
    """Everything the planner's log handlers write while the block runs."""
    stream = io.StringIO()
    handlers = [h for h in logging.getLogger().handlers if isinstance(h, logging.StreamHandler)
                and logs.FILTER in h.filters and not type(h).__module__.startswith("_pytest")]
    assert handlers
    saved = [(h, h.stream) for h in handlers]
    for handler in handlers:
        handler.setStream(stream)
    try:
        yield stream
    finally:
        for handler, old in saved:
            handler.setStream(old)


def _markers():
    """Made-up values of 16 or more random characters, none of them a token's shape."""
    return {"valid": secrets.token_hex(32), "mistyped": secrets.token_urlsafe(24),
            "gone": secrets.token_hex(32), "answer": f"answer-{secrets.token_hex(12)}"}


def _everything_sent(stream):
    sent = "\n".join(m.subject + "\n" + m.body + "\n" + str(m.message()) for m in mail.outbox)
    return stream.getvalue() + "\n" + sent


def _no_trace(text, marks, token):
    for value in (token, token.upper(), *marks.values()):
        assert value not in text, value
    assert "form_token" not in text and "WSGIRequest" not in text
    for name, value in BASE.items():
        for pattern in (f"{name}={value}", f"'{name}': ['{value}']", f"'{name}': '{value}'"):
            assert pattern not in text, pattern


@pytest.mark.parametrize("on", [True, False])
def test_ac4_confirm_delete_and_its_confirmation_log_and_mail_nothing_with_the_switch_on_and_off(
        on, settings):
    settings.ADMINS = [("Farm test", ADMIN_ADDRESS)]
    token, _ = _step2("en")
    marks = _markers()
    settings.PLANNER_PUBLIC = on
    mail.outbox.clear()
    with _console() as stream:
        client = Client(raise_request_exception=False)
        for lang in LANGS:
            for template in ADDRESSES:
                address = template.format(lang=lang)
                for value in (token, marks["valid"], marks["mistyped"], marks["gone"]):
                    response = client.post(address, {"form_token": value, "county": marks["answer"],
                                                     "layers": marks["answer"]})
                    assert response.status_code == 200, address
                    client.get(address + "?t=" + marks["answer"])
        # malformed paths under the new addresses
        for path in ("/planner/en/delete/x/", f"/planner/en/delete/confirm/{marks['mistyped']}/",
                     "/planner/sw/delete//", f"/planner/en/delete/confirm/{token}",
                     f"/planner/en/confirm/{marks['valid']}/", "/planner/fr/delete/"):
            for response in (client.post(path, {"form_token": token}), client.get(path)):
                assert response.status_code == 200, path
        _post("en", "delete/confirm", token)                # then the deleted token itself
        for template in ADDRESSES:
            assert client.post(template.format(lang="en"), {"form_token": token}).status_code == 200
    _no_trace(_everything_sent(stream), marks, token)
    assert mail.outbox == []                                # nothing is an error: no email at all


@pytest.mark.parametrize("on", [True, False])
@pytest.mark.parametrize("name", ["delete", "delete/confirm"])
def test_ac4_a_forced_error_inside_a_new_view_answers_the_busy_page_and_logs_and_mails_no_token(
        name, on, settings, monkeypatch):
    settings.ADMINS = [("Farm test", ADMIN_ADDRESS)]
    settings.DEBUG = False
    token, _ = _step2("en")
    marks = _markers()

    def broken(*args, **kwargs):
        raise RuntimeError(f"broken while holding {token} {marks['valid']} {marks['answer']}")

    monkeypatch.setattr(plans, "delete_now" if name == "delete/confirm" else "arrangement_value", broken)
    settings.PLANNER_PUBLIC = on
    mail.outbox.clear()
    with _console() as stream:
        response = Client(raise_request_exception=False).post(
            f"/planner/en/{name}/", {"form_token": token, "county": marks["answer"]})
    assert response.status_code == 200
    page = response.content.decode()
    if on:
        assert _busy(page) and not _is_expired(page)
        assert wording.text("expired_title", "en") not in page
        assert len(mail.outbox) == 1 and mail.outbox[0].to == [ADMIN_ADDRESS]
        assert "details withheld" in _everything_sent(stream) and "RuntimeError" in _everything_sent(stream)
    else:
        assert wording.text("not_available_title", "en") in page
        assert mail.outbox == []
    _no_trace(_everything_sent(stream), marks, token)
    assert _exists(token)                                   # the plan was not claimed deleted


def test_ac4_a_forced_error_in_the_plan_lookup_of_each_new_view_logs_no_token(settings, monkeypatch):
    settings.ADMINS = [("Farm test", ADMIN_ADDRESS)]
    settings.DEBUG = False
    token, _ = _step2("en")
    marks = _markers()

    def broken(*args, **kwargs):
        raise RuntimeError(f"down while reading {token}")

    monkeypatch.setattr(plans, "lookup", broken)
    mail.outbox.clear()
    with _console() as stream:
        for name in ("delete", "delete/confirm"):
            response = Client(raise_request_exception=False).post(
                f"/planner/sw/{name}/", {"form_token": token})
            assert response.status_code == 200 and _busy(response.content.decode(), "sw")
    assert len(mail.outbox) == 2
    _no_trace(_everything_sent(stream), marks, token)


# ------------------------------------------------------------------ AC5

def _county_note_everywhere(page, lang):
    plain = _plain(page)
    note = wording.text("county_note", lang)
    assert note in plain
    # the plain text; the drawing block's own copy is in the page too, so the note shows in every part
    assert plain.count(note) >= 1
    left = plain.replace(note, " ")
    for name in ("siting_distance",):
        found = check._PLAIN[name].search(left)
        assert not found, (name, found and found.group(0))
    return plain


@pytest.mark.parametrize("name", CONFIRMED)
@pytest.mark.parametrize("lang", LANGS)
def test_ac5_every_confirmed_step_2_page_carries_the_county_note_and_no_siting_distance(name, lang):
    token, page = _step2(lang, case_by_name(name))
    plain = _county_note_everywhere(page, lang)
    assert wording.text("keep.heading", lang) in plain and wording.text("step2.materials_heading", lang) in plain
    # the section and each of its lines are on the page that is shown again by Open and by Help
    for later in (_post(lang, "open", token), _post(lang, "help", token)):
        _county_note_everywhere(later, lang)
    for line in (wording.text("keep.answers", lang), wording.text("notice_no_copy", lang)):
        assert not check._PLAIN["siting_distance"].search(line)


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_the_step_1_page_and_the_confirmation_page_hold_no_siting_distance_either(lang):
    token, page = _submit(lang)
    _county_note_everywhere(page, lang)
    ask = _plain(_post(lang, "delete", token))
    assert not check._PLAIN["siting_distance"].search(ask)


def _print_css(source):
    return "".join(re.findall(r"@media print\{(.*?)\n\}", source, flags=re.S))


@pytest.mark.parametrize("name", ["plan", "step2"])
def test_ac5_printed_the_section_is_there_and_only_the_delete_form_is_hidden(name):
    source = (ROOT / "templates" / "planner" / f"{name}.html").read_text(encoding="utf-8")
    printed = _print_css(source)
    assert "form.screen{height:0;overflow:hidden;visibility:hidden;margin:0}" in printed
    assert "display:none" not in printed.replace("a.screen{display:none}", "")
    assert ".keep" not in printed and "section" not in printed
    for kind in ("step1", "step2"):
        _, page = _make(kind)
        section = re.search(r'<section class="keep">(.*?)</section>', page, flags=re.S).group(1)
        before_form = section.split("<form")[0]
        assert "screen" not in before_form
        assert len(re.findall(r'<form class="screen"', section)) == 1
        assert 'class="screen"' not in re.sub(r"<form class=\"screen\".*?</form>", "", section, flags=re.S)


# ------------------------------------------------------------- the shape of the work

def test_the_new_views_stand_before_the_catch_all_and_read_nothing_of_the_visitor():
    from django.urls import resolve

    for lang in LANGS:
        assert resolve(f"/planner/{lang}/delete/").func is views.delete_ask
        assert resolve(f"/planner/{lang}/delete/confirm/").func is views.delete_confirmed
    assert resolve("/planner/en/delete/x/").func is views.unmatched
    body = Path(views.__file__).read_text(encoding="utf-8")
    start = body.index("# ------------------------------------------------------ delete now")
    end = body.index("def unmatched", start)
    delete_code = body[start:end]
    for forbidden in ("request.user", "request.session", "request.COOKIES", "request.META", "print(",
                      "set_cookie", "redirect"):
        assert forbidden not in delete_code, forbidden
    assert plans.delete_now.__doc__


def test_the_sweep_still_returns_exactly_deleted_and_cleared():
    assert set(jobs.sweep()) == {"deleted", "cleared"}

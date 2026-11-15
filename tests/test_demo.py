"""Local demo (config.settings.demo): the synthetic seed, the demo phone
page, and that nothing of it reaches other environments. Synthetic data."""
import re

import pytest

from apps.core import policy
from apps.demo import phone, seed
from apps.farmers.models import Farmer
from apps.orders.models import GroupOrder, OrderLine

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


@pytest.fixture
def demo(settings, tmp_path):
    settings.DEMO = True
    settings.DEMO_DIR = tmp_path
    settings.SMS_ADAPTER = "apps.demo.phone.DemoPhoneAdapter"
    settings.ROOT_URLCONF = "config.urls_demo"
    labels = seed.populate(on_reply=phone.record_reply)
    phone.save_labels(labels)
    return labels


def test_seed_builds_the_demo_world(demo):
    assert len(demo) == 19  # komy, 5 parties, 13 farmers
    assert all(re.fullmatch(r"\+2547991\d{5}", n) for n in demo)
    with policy.system_scope("test"):
        assert sum(1 for f in Farmer.objects.all() if f.is_registered) == 12
        assert Farmer.objects.count() == 13
        delivered = GroupOrder.objects.get(state=GroupOrder.DELIVERED)
        assert delivered.lines.filter(status=OrderLine.JOINED).count() == 11
        assert delivered.lines.filter(collection="collected").count() == 9
        open_order = GroupOrder.objects.get(state=GroupOrder.OPEN)
        assert open_order.lines.count() == 4
    timeline = phone.timeline()
    assert any(m["direction"] == "out" and m["body"].endswith("ACCEPT") for m in timeline)
    assert any(m["direction"] == "out" and m["body"].endswith("KUBALI") for m in timeline)


def test_seed_refuses_a_second_run(demo):
    with pytest.raises(seed.AlreadySeeded):
        seed.populate()


def test_phone_page_shows_messages_and_replies_through_the_webhook(demo, client):
    response = client.get("/demo/phones/")
    page = response.content.decode()
    assert response.status_code == 200
    assert "Demo Farmer Mwangi (not yet replied)" in page
    assert re.search(r"authenticator code now: \d{6}", page)

    waiting = seed.number(22)
    code = re.search(r"(?<!\d)(\d{6})(?!\d)", [m for m in phone.timeline() if m["to"] == waiting][-1]["body"]).group(1)
    response = client.post("/demo/phones/", {"number": waiting, "text": f"{code} ACCEPT"})
    assert response.status_code == 302
    with policy.system_scope("test"):
        assert sum(1 for f in Farmer.objects.all() if f.is_registered) == 13


def test_demo_is_off_outside_the_demo_settings(settings, client):
    assert "apps.demo" not in settings.INSTALLED_APPS
    assert not getattr(settings, "DEMO", False)
    assert client.get("/demo/phones/").status_code == 404

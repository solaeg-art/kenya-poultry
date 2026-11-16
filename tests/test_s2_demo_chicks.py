"""The local demo's chick orders (SLICE-002): seeded through the same
services as the pages, synthetic data only, demo settings only."""
import pytest

from apps.core import clock, policy, switches
from apps.core.models import Alert
from apps.demo import phone, seed
from apps.orders import evening
from apps.orders.models import DeliveryProblem, EndOfDayReport, GroupOrder

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


@pytest.fixture
def demo(settings, tmp_path):
    settings.DEMO = True
    settings.DEMO_DIR = tmp_path
    settings.SMS_ADAPTER = "apps.demo.phone.DemoPhoneAdapter"
    settings.ROOT_URLCONF = "config.urls_demo"
    labels = seed.populate(on_reply=phone.record_reply)
    labels.update(seed.populate_chicks())
    phone.save_labels(labels)
    return labels


def test_demo_has_a_played_out_chick_evening_and_one_still_to_report(demo, client):
    assert switches.class_on("chicks")
    assert "Supplier: Demo Hatchery Ltd (day-old chicks)" in demo.values()
    orders = list(GroupOrder.objects.filter(product__product_class="chicks").order_by("delivery_date"))
    assert len(orders) == 2 and all(o.state == GroupOrder.DELIVERED for o in orders)
    past, today = orders
    assert today.delivery_date == clock.today_eat()

    with policy.system_scope("test"):
        past_lines = list(past.lines.filter(status="joined").order_by("joined_at"))
        states = [evening.final_state(line) for line in past_lines]
        assert states[:8] == ["collected"] * 8
        assert states[8:] == ["taken_back", "not_collected_take_back_unconfirmed"]
        assert DeliveryProblem.objects.filter(order=past, problem_type="dead_chicks", quantity=6).exists()
        assert today.lines.filter(collection="collected").count() == 6
        assert today.lines.filter(collection="").count() == 4
    assert EndOfDayReport.objects.filter(order=past, late=False).exists()
    assert not EndOfDayReport.objects.filter(order=today).exists()
    for kind in ("chick_calls_overdue", "chick_take_back_unconfirmed"):
        assert any(past.ref in a.message for a in Alert.objects.filter(kind=kind))

    page = client.get("/demo/phones/").content.decode()
    assert "Demo Hatchery Ltd" in page and "komy alerts" in page

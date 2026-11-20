"""After a helper records a delivery problem or a dropout, the helper lands on
the farmer's page with a confirmation. Helpers may open only open orders, so
the order's page refused them with "out of scope" and logged a refused
attempt, although the action had been saved. Synthetic data only."""
import pytest

from apps.core import policy
from apps.core.models import AccessLog
from apps.orders import delivery
from apps.orders.models import DeliveryProblem, OrderLine
from tests.test_task001_access import signed_in_client
from tests.test_task005_delivery import going_ahead

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def refused_count():
    return AccessLog.objects.filter(outcome="refused").count()


def test_problem_on_a_delivered_order_lands_on_the_farmer_page_with_a_confirmation(world, client):
    order, farmers, lines = going_ahead(world, [1] * 10)
    delivery.mark_delivered(world.pickup_actor(), order.id)
    h = signed_in_client(client, world.helper, "helper")
    before = refused_count()
    response = h.post(f"/lines/{lines[0].id}/problem/", {"problem_type": "short", "quantity": "1"}, follow=True)
    assert response.redirect_chain[-1][0] == f"/farmers/{farmers[0].id}/"
    page = response.content.decode()
    assert response.status_code == 200 and "Problem recorded." in page and "out of scope" not in page
    assert refused_count() == before
    with policy.system_scope("test"):
        assert DeliveryProblem.objects.filter(order=order, problem_type="short").count() == 1


def test_refused_problem_shows_the_reason_on_the_farmer_page(world, client):
    order, farmers, lines = going_ahead(world, [1] * 10)
    delivery.mark_delivered(world.pickup_actor(), order.id)
    h = signed_in_client(client, world.helper, "helper")
    response = h.post(f"/lines/{lines[0].id}/problem/", {"problem_type": "not_a_type", "quantity": "1"}, follow=True)
    assert response.redirect_chain[-1][0] == f"/farmers/{farmers[0].id}/"
    page = response.content.decode()
    assert 'class="alert error"' in page and "Problem recorded." not in page
    with policy.system_scope("test"):
        assert not DeliveryProblem.objects.filter(order=order).exists()


def test_dropout_on_a_going_ahead_order_lands_on_the_farmer_page_with_a_confirmation(world, client):
    order, farmers, lines = going_ahead(world, [1] * 12)
    h = signed_in_client(client, world.helper, "helper")
    before = refused_count()
    response = h.post(f"/lines/{lines[0].id}/dropout/", follow=True)
    assert response.redirect_chain[-1][0] == f"/farmers/{farmers[0].id}/"
    page = response.content.decode()
    assert response.status_code == 200 and "Dropout recorded." in page and "out of scope" not in page
    assert refused_count() == before
    with policy.system_scope("test"):
        assert OrderLine.objects.get(id=lines[0].id).status != OrderLine.objects.get(id=lines[1].id).status

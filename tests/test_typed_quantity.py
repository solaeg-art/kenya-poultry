"""A helper's typed quantity that is not a whole number gets a clear message,
never a server error, and records nothing. Synthetic data only."""
import pytest

from apps.core import policy
from apps.orders import delivery
from apps.orders.models import DeliveryProblem, OrderLine
from tests import factories
from tests.test_task001_access import signed_in_client
from tests.test_task005_delivery import going_ahead

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

MESSAGE = "Enter the quantity as a whole number, for example 3."
NOT_WHOLE = ["three", "2.5", "-3", "3 bags", "٣"]  # the last is an Arabic-Indic three


@pytest.mark.parametrize("typed", NOT_WHOLE)
def test_problem_quantity_not_a_whole_number_is_refused_with_a_message(world, client, typed):
    order, farmers, lines = going_ahead(world, [1] * 10)
    delivery.mark_delivered(world.pickup_actor(), order.id)
    h = signed_in_client(client, world.helper, "helper")
    response = h.post(f"/lines/{lines[0].id}/problem/", {"problem_type": "short", "quantity": typed}, follow=True)
    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == f"/farmers/{farmers[0].id}/"
    assert MESSAGE in response.content.decode()
    with policy.system_scope("test"):
        assert not DeliveryProblem.objects.filter(order=order).exists()


def test_problem_quantity_blank_or_padded_digits_still_works(world, client):
    order, farmers, lines = going_ahead(world, [1] * 10)
    delivery.mark_delivered(world.pickup_actor(), order.id)
    h = signed_in_client(client, world.helper, "helper")
    h.post(f"/lines/{lines[0].id}/problem/", {"problem_type": "late", "quantity": ""})
    h.post(f"/lines/{lines[1].id}/problem/", {"problem_type": "short", "quantity": " 2 "})
    with policy.system_scope("test"):
        quantities = sorted(DeliveryProblem.objects.filter(order=order).values_list("quantity", flat=True),
                            key=lambda q: (q is not None, q))
    assert quantities == [None, 2]


@pytest.mark.parametrize("typed", NOT_WHOLE)
def test_join_quantity_not_a_whole_number_is_refused_with_a_message(world, client, typed):
    order = factories.open_order(world)
    farmer = factories.register_farmer(world, group=order.group)
    h = signed_in_client(client, world.helper, "helper")
    response = h.post(f"/orders/{order.id}/join/", {"farmer": str(farmer.id), "quantity": typed}, follow=True)
    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == f"/orders/{order.id}/"
    assert MESSAGE in response.content.decode()
    with policy.system_scope("test"):
        assert not OrderLine.objects.filter(order=order).exists()

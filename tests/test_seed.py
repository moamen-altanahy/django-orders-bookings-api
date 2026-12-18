"""The seed script is part of the standard, so it is tested like code: it loads the edge cases and
running it twice changes nothing."""
import pytest
from django.core.management import call_command
from django.contrib.auth import get_user_model

from orders.models import Order, OrderStatus


@pytest.mark.django_db
def test_seed_loads_the_edge_cases():
    call_command("seed_demo", verbosity=0)
    statuses = set(Order.objects.values_list("status", flat=True))
    assert {OrderStatus.COMPLETED, OrderStatus.CONFIRMED, OrderStatus.PENDING, OrderStatus.CANCELLED} <= statuses
    assert Order.objects.filter(title__icontains="payment still outstanding").exists(), "the unpaid-but-delivered case"
    assert Order.objects.filter(title__icontains="Old booking").exists(), "the stale booking case"
    assert get_user_model().objects.filter(role="customer").count() >= 3


@pytest.mark.django_db
def test_seed_is_idempotent():
    call_command("seed_demo", verbosity=0)
    first = (Order.objects.count(), get_user_model().objects.count())
    call_command("seed_demo", verbosity=0)
    assert (Order.objects.count(), get_user_model().objects.count()) == first

"""Seed a believable order book, including the cases that usually break a first demo.

Idempotent: run it twice and the second run changes nothing. Every row is keyed on something stable
(a username, a title), so the command is safe in CI, on staging, and on a fresh local database.

    python manage.py seed_demo
"""
from __future__ import annotations

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Role
from notifications.models import Notification
from orders.models import Order, OrderStatus

User = get_user_model()

CUSTOMERS = [
    {"username": "customer.mona", "first_name": "Mona", "last_name": "Hassan", "email": "mona@example.com"},
    {"username": "customer.adel", "first_name": "Adel", "last_name": "Fathy", "email": "adel@example.com"},
    {"username": "customer.sara", "first_name": "Sara", "last_name": "Nabil", "email": "sara@example.com"},
    {"username": "customer.nobody", "first_name": "Nour", "last_name": "Kamal", "email": ""},
]

STAFF = [
    {"username": "staff.hoda", "first_name": "Hoda", "last_name": "Sami", "email": "hoda@example.com"},
]

# title -> the state the order should end up in, and how old it is in days
ORDERS = [
    ("Wedding hall booking, 120 guests", OrderStatus.COMPLETED, 40),
    ("Weekly bakery delivery", OrderStatus.IN_PROGRESS, 6),
    ("Birthday cake, nut allergy on the order", OrderStatus.CONFIRMED, 3),
    ("Catering quote for a school event", OrderStatus.PENDING, 1),
    ("Table for two, cancelled by the customer", OrderStatus.CANCELLED, 12),
    # the case a demo usually misses: delivered, never paid
    ("Delivered order, payment still outstanding", OrderStatus.COMPLETED, 20),
    # the awkward one: a booking for a date in the past that nobody closed
    ("Old booking nobody closed", OrderStatus.PENDING, 120),
    ("Order with a very long note " + "x" * 120, OrderStatus.CONFIRMED, 2),
]


class Command(BaseCommand):
    help = "Load a believable order book with the edge cases, idempotently."

    @transaction.atomic
    def handle(self, *args, **options):
        created = {"users": 0, "orders": 0, "notifications": 0}

        staff, made = User.objects.get_or_create(
            username="staff.seed",
            defaults={"first_name": "Seed", "last_name": "Staff", "email": "staff.seed@example.com",
                      "role": Role.STAFF},
        )
        created["users"] += int(made)
        # always set it: a freshly created user has an empty password, which Django counts as usable,
        # so a "only if missing" check leaves the account impossible to sign in to
        staff.set_password("seed-only-not-for-production")
        staff.save()

        for row in STAFF:
            _, made = User.objects.get_or_create(username=row["username"], defaults={**row, "role": Role.STAFF})
            created["users"] += int(made)

        customers = []
        for row in CUSTOMERS:
            user, made = User.objects.get_or_create(username=row["username"], defaults={**row, "role": Role.CUSTOMER})
            created["users"] += int(made)
            customers.append(user)

        now = timezone.now()
        for index, (title, status, age_days) in enumerate(ORDERS):
            customer = customers[index % len(customers)]
            order, made = Order.objects.get_or_create(
                customer=customer,
                title=title,
                defaults={
                    "status": status,
                    "scheduled_at": now - timedelta(days=age_days),
                    "notes": "" if index % 3 else "seeded edge case",
                },
            )
            if made:
                created["orders"] += 1
                # a created order writes the notification a real create would write
                _, notified = Notification.objects.get_or_create(
                    recipient=customer,
                    order=order,
                    event="created",
                    defaults={"message": f"تم استلام طلبك #{order.pk}: {order.title}."},
                )
                created["notifications"] += int(notified)

        from django.apps import apps as django_apps

        self.stdout.write(
            f"seeded: {created['users']} users, {created['orders']} orders, "
            f"{created['notifications']} notifications"
        )
        for model in django_apps.get_models():
            if model._meta.app_label not in {"orders", "notifications", "accounts"}:
                continue
            try:
                n = model.objects.count()
            except Exception:  # noqa: BLE001
                continue
            self.stdout.write(f"  {model._meta.db_table}: {n} rows")

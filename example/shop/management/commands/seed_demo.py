"""Fill the demo database with a year of realistic-looking data."""

import datetime as dt
import random
from decimal import Decimal

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand
from django.utils import timezone

from shop.models import Customer, Order, Product, Ticket

FIRST = [
    "Ava",
    "Liam",
    "Noah",
    "Mia",
    "Zara",
    "Omar",
    "Ivy",
    "Leo",
    "Nora",
    "Ezra",
    "Aria",
    "Kai",
    "Luca",
    "Sana",
    "Hugo",
]
LAST = [
    "Khan",
    "Smith",
    "Garcia",
    "Chen",
    "Patel",
    "Müller",
    "Rossi",
    "Silva",
    "Kim",
    "Novak",
    "Haddad",
    "Okafor",
]
COUNTRIES = [
    "United States",
    "Germany",
    "Pakistan",
    "United Kingdom",
    "Brazil",
    "India",
    "Japan",
    "Canada",
]
PRODUCTS = [
    ("Trail Hoodie", "apparel", "64.00"),
    ("Merino Tee", "apparel", "39.00"),
    ("Rain Shell", "apparel", "129.00"),
    ("Daypack 22L", "gear", "89.00"),
    ("Headlamp", "gear", "34.00"),
    ("Water Filter", "gear", "45.00"),
    ("Field Guide", "books", "24.00"),
    ("Map Atlas", "books", "32.00"),
    ("Route Planner Pro", "digital", "12.00"),
    ("Offline Maps", "digital", "8.00"),
    ("Camp Stove", "gear", "74.00"),
    ("Wool Socks", "apparel", "18.00"),
]
SUBJECTS = [
    "Order not received",
    "Wrong size",
    "Refund request",
    "Login issue",
    "Invoice copy",
    "Damaged item",
    "Change address",
]


class Command(BaseCommand):
    help = "Create demo data and an admin/admin superuser."

    def handle(self, *args, **options):
        rng = random.Random(7)
        now = timezone.now()
        Order.objects.all().delete()
        Ticket.objects.all().delete()
        Customer.objects.all().delete()
        Product.objects.all().delete()
        LogEntry.objects.all().delete()

        user, _ = User.objects.get_or_create(
            username="admin", defaults={"email": "admin@example.com"}
        )
        user.first_name, user.last_name = "Sam", "Rivera"
        user.is_staff = user.is_superuser = True
        user.set_password("admin")
        user.save()
        helper, _ = User.objects.get_or_create(
            username="jordan",
            defaults={
                "first_name": "Jordan",
                "last_name": "Lee",
                "is_staff": True,
                "is_superuser": True,
            },
        )

        def when(max_days, bias=1.6):
            # skew towards recent dates so charts show growth
            days = max_days * (rng.random() ** bias)
            return now - dt.timedelta(days=days, minutes=rng.randint(0, 1440))

        products = [
            Product.objects.create(
                name=name,
                sku=f"SKU-{i:04d}",
                category=cat,
                price=Decimal(price),
                in_stock=rng.random() > 0.15,
                created_at=when(400, 1),
                position=(i + 1) * 10,
            )
            for i, (name, cat, price) in enumerate(PRODUCTS)
        ]
        customers = [
            Customer.objects.create(
                name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                email=f"user{i}@example.com",
                country=rng.choice(COUNTRIES),
                plan=rng.choices(["free", "starter", "pro", "enterprise"], [50, 25, 18, 7])[0],
                is_active=rng.random() > 0.1,
                created_at=when(400),
            )
            for i in range(420)
        ]
        orders = []
        for i in range(1600):
            product = rng.choice(products)
            qty = rng.choices([1, 2, 3], [70, 22, 8])[0]
            orders.append(
                Order(
                    reference=f"ORD-{10000 + i}",
                    customer=rng.choice(customers),
                    product=product,
                    quantity=qty,
                    total=product.price * qty,
                    status=rng.choices(["pending", "paid", "shipped", "refunded"], [10, 30, 55, 5])[
                        0
                    ],
                    created_at=when(380),
                )
            )
        Order.objects.bulk_create(orders)
        Ticket.objects.bulk_create(
            [
                Ticket(
                    subject=rng.choice(SUBJECTS),
                    customer=rng.choice(customers),
                    priority=rng.choices(["low", "normal", "high", "urgent"], [20, 55, 18, 7])[0],
                    resolved=rng.random() > 0.3,
                    opened_at=when(200),
                )
                for _ in range(260)
            ]
        )

        ct = ContentType.objects.get_for_model(Order)
        sample = list(Order.objects.order_by("?")[:180])
        for order in sample:
            flag = rng.choices([ADDITION, CHANGE, DELETION], [30, 60, 10])[0]
            entry = LogEntry.objects.create(
                user=rng.choice([user, user, helper]),
                content_type=ct,
                object_id=str(order.pk),
                object_repr=str(order),
                action_flag=flag,
                change_message="[]",
            )
            LogEntry.objects.filter(pk=entry.pk).update(action_time=when(60, 1.2))
        self.stdout.write(self.style.SUCCESS("Demo data ready. Log in with admin / admin."))

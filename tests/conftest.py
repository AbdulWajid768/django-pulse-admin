import datetime as dt
from decimal import Decimal

import pytest
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth.models import Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.utils import timezone

from tests.testapp.models import Customer, Event, Order, Tag


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(
        "root", "root@example.com", "pw", first_name="Ada", last_name="Lovelace"
    )


@pytest.fixture
def staff(db):
    """Staff user with view permission on customers only."""
    user = User.objects.create_user("staff", "staff@example.com", "pw", is_staff=True)
    ct = ContentType.objects.get_for_model(Customer)
    user.user_permissions.add(Permission.objects.get(content_type=ct, codename="view_customer"))
    return user


@pytest.fixture
def admin_client(client, superuser):
    client.force_login(superuser)
    return client


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def _at(days_ago, hour=12):
    now = timezone.localtime()
    value = (now - dt.timedelta(days=days_ago)).replace(
        hour=hour, minute=0, second=0, microsecond=0
    )
    return value


@pytest.fixture
def data(db, superuser):
    """Customers, orders, tags and events spread over the last ~70 days."""
    customers = []
    tiers = ["free", "pro", "team"]
    for i in range(12):
        c = Customer.objects.create(
            name=f"Customer {i}", email=f"c{i}@example.com", tier=tiers[i % 3], is_active=i % 4 != 0
        )
        # auto_now_add ignores the value on create, so set it afterwards
        Customer.objects.filter(pk=c.pk).update(created_at=_at(i * 6))
        customers.append(c)
    today = timezone.localdate()
    statuses = ["new", "paid", "shipped", "refunded"]
    for i in range(20):
        Order.objects.create(
            customer=customers[i % 5],
            reference=f"ORD-{1000 + i}",
            total=Decimal("10.50") * (i + 1),
            status=statuses[i % 4],
            placed_on=today - dt.timedelta(days=i * 2),
            note="=HYPERLINK(evil)" if i == 0 else "",
        )
    for name in ["alpha", "beta"]:
        Tag.objects.create(name=name)
    Event.objects.create(title="Launch", timestamp=_at(1), owner=superuser)
    Event.objects.create(title="Mine", timestamp=_at(3), owner=None)
    ct = ContentType.objects.get_for_model(Customer)
    for i, flag in enumerate([ADDITION, CHANGE, CHANGE, DELETION]):
        entry = LogEntry.objects.create(
            user=superuser,
            content_type=ct,
            object_id=str(customers[i].pk),
            object_repr=str(customers[i]),
            action_flag=flag,
            change_message="[]",
        )
        LogEntry.objects.filter(pk=entry.pk).update(action_time=_at(i))
    return {"customers": customers}

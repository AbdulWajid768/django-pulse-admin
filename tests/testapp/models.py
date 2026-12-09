import uuid

from django.db import models


class Customer(models.Model):
    TIERS = [("free", "Free"), ("pro", "Pro"), ("team", "Team")]

    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True)
    tier = models.CharField(max_length=10, choices=TIERS, default="free")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Order(models.Model):
    STATUS = [("new", "New"), ("paid", "Paid"), ("shipped", "Shipped"), ("refunded", "Refunded")]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="orders")
    reference = models.CharField(max_length=40)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=STATUS, default="new")
    placed_on = models.DateField()
    note = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.reference


class Tag(models.Model):
    """No date field at all."""

    name = models.CharField(max_length=40)

    def __str__(self):
        return self.name


class Event(models.Model):
    """A date field found only through DATE_FIELD_CANDIDATES."""

    title = models.CharField(max_length=40)
    timestamp = models.DateTimeField()
    owner = models.ForeignKey("auth.User", null=True, blank=True, on_delete=models.SET_NULL)

    def __str__(self):
        return self.title


class Step(models.Model):
    """Ordered by hand: drag and drop on the change list and in inlines."""

    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.CASCADE)
    title = models.CharField(max_length=40)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return self.title


class Voucher(models.Model):
    """A UUID primary key, with rows each staff user sees only if they own them."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=20)
    owner = models.ForeignKey("auth.User", null=True, blank=True, on_delete=models.SET_NULL)

    def __str__(self):
        return self.code

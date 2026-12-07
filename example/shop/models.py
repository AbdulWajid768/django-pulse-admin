from django.db import models


class Customer(models.Model):
    PLANS = [("free", "Free"), ("starter", "Starter"), ("pro", "Pro"), ("enterprise", "Enterprise")]

    name = models.CharField(max_length=120)
    email = models.EmailField()
    country = models.CharField(max_length=60)
    plan = models.CharField(max_length=20, choices=PLANS, default="free")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField()

    def __str__(self):
        return self.name


class Product(models.Model):
    CATEGORIES = [
        ("apparel", "Apparel"),
        ("gear", "Gear"),
        ("books", "Books"),
        ("digital", "Digital"),
    ]

    name = models.CharField(max_length=120)
    sku = models.CharField(max_length=20, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORIES)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    in_stock = models.BooleanField(default=True)
    created_at = models.DateTimeField()
    position = models.PositiveIntegerField(default=0, help_text="Drag rows to reorder.")

    class Meta:
        ordering = ["position", "name"]

    def __str__(self):
        return self.name


class Order(models.Model):
    STATUS = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("shipped", "Shipped"),
        ("refunded", "Refunded"),
    ]

    reference = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="orders")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="orders")
    quantity = models.PositiveIntegerField(default=1)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS, default="pending")
    created_at = models.DateTimeField()

    def __str__(self):
        return self.reference


class Ticket(models.Model):
    PRIORITY = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")]

    subject = models.CharField(max_length=160)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="tickets")
    priority = models.CharField(max_length=10, choices=PRIORITY, default="normal")
    resolved = models.BooleanField(default=False)
    resolution = models.TextField(blank=True, help_text="Shown once the ticket is resolved.")
    opened_at = models.DateTimeField()

    def __str__(self):
        return self.subject

from django.contrib import admin

from pulse_admin.analytics import bucket_start
from pulse_admin.dashboard import (
    ActivityWidget,
    AppsWidget,
    ChartWidget,
    HealthWidget,
    KPIWidget,
    MetricWidget,
    ModelSizesWidget,
    RecentActionsWidget,
    TeamWidget,
    TrendWidget,
)
from pulse_admin.filters import DateRangeFilter, NumericRangeFilter
from pulse_admin.options import PulseModelAdmin

from .models import Customer, Order, Product, Ticket


@admin.register(Customer)
class CustomerAdmin(PulseModelAdmin):
    list_display = ["name", "email", "country", "plan", "is_active", "created_at"]
    list_filter = ["plan", "is_active", "country"]
    search_fields = ["name", "email"]
    date_hierarchy = "created_at"
    # Each fieldset with the "tab" class becomes a tab.
    fieldsets = [
        ("Profile", {"fields": ["name", "email", "country"], "classes": ["tab"]}),
        ("Plan", {"fields": ["plan", "is_active"], "classes": ["tab"]}),
        ("Dates", {"fields": ["created_at"], "classes": ["tab"]}),
    ]


@admin.register(Product)
class ProductAdmin(PulseModelAdmin):
    list_display = ["name", "sku", "category", "price", "in_stock"]
    list_filter = ["category", "in_stock"]
    search_fields = ["name", "sku"]
    pulse_sortable = "position"  # drag rows into order


@admin.register(Order)
class OrderAdmin(PulseModelAdmin):
    list_display = ["reference", "customer", "product", "quantity", "total", "status", "created_at"]
    list_filter = [
        "status",
        ("created_at", DateRangeFilter),
        ("total", NumericRangeFilter),
        "product",
    ]
    search_fields = ["reference", "customer__name"]
    list_select_related = ["customer", "product"]
    autocomplete_fields = ["customer"]
    date_hierarchy = "created_at"


@admin.register(Ticket)
class TicketAdmin(PulseModelAdmin):
    list_display = ["subject", "customer", "priority", "resolved", "opened_at"]
    list_filter = ["priority", "resolved"]
    search_fields = ["subject"]
    # "Resolution" appears only while "Resolved" is ticked.
    pulse_conditional_fields = {"resolution": {"resolved": True}}

    def pulse_badge(self, request):
        """Open tickets, shown next to "Tickets" in the sidebar."""
        return Ticket.objects.filter(resolved=False).count(), "danger"


def pending_orders(request):
    """Sidebar badge for orders, set with PULSE_ADMIN["MODEL_BADGES"]."""
    return Order.objects.filter(status="pending").count(), "warning"


def revenue(dashboard):
    from django.db.models import Sum
    from django.db.models.functions import TruncDate

    period = dashboard.period
    current = Order.objects.filter(created_at__gte=period.start, created_at__lt=period.end)
    previous = Order.objects.filter(
        created_at__gte=period.previous_start, created_at__lt=period.start
    )
    totals = {}
    rows = current.annotate(day=TruncDate("created_at")).values("day").annotate(v=Sum("total"))
    for row in rows.values_list("day", "v"):
        bucket = bucket_start(row[0], period.granularity)
        totals[bucket] = totals.get(bucket, 0) + float(row[1])
    return {
        "value": float(current.aggregate(v=Sum("total"))["v"] or 0),
        "previous": float(previous.aggregate(v=Sum("total"))["v"] or 0),
        "series": [totals.get(bucket, 0) for bucket in period.buckets],
    }


def revenue_by_category(dashboard):
    from django.db.models import Sum

    period = dashboard.period
    rows = (
        Order.objects.filter(created_at__gte=period.start, created_at__lt=period.end)
        .values("product__category")
        .annotate(value=Sum("total"))
        .order_by("-value")
    )
    labels = dict(Product.CATEGORIES)
    return [
        {"label": labels.get(r["product__category"], "?"), "value": float(r["value"])} for r in rows
    ]


# Dashboard layout for the demo: the built-in widgets plus two custom ones.
admin.site.get_dashboard_widgets = lambda request: [
    KPIWidget,
    TrendWidget,
    (MetricWidget, {"title": "Revenue", "value": revenue, "prefix": "$", "icon": "card"}),
    ActivityWidget,
    RecentActionsWidget,
    ModelSizesWidget,
    TeamWidget,
    (
        ChartWidget,
        {
            "title": "Revenue by category",
            "kind": "bars",
            "data": revenue_by_category,
            "width": "two-thirds",
            "icon": "tag",
        },
    ),
    HealthWidget,  # superusers only
    AppsWidget,
]

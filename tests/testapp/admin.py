from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, User

from pulse_admin.options import PulseModelAdmin, PulseModelAdminMixin

from .models import Customer, Event, Order, Step, Tag, Voucher


@admin.register(Customer)
class CustomerAdmin(PulseModelAdmin):
    list_display = ["name", "email", "tier", "is_active", "created_at"]
    list_filter = ["tier", "is_active"]
    search_fields = ["name", "email"]


@admin.register(Order)
class OrderAdmin(PulseModelAdmin):
    list_display = ["reference", "customer", "status", "total", "placed_on", "shouty"]
    list_filter = ["status", "customer"]
    search_fields = ["reference", "customer__name"]
    pulse_date_field = "placed_on"
    date_hierarchy = "placed_on"

    @admin.display(description="Shouty")
    def shouty(self, obj):
        return obj.reference.upper()


@admin.register(Step)
class StepAdmin(PulseModelAdmin):
    list_display = ["title", "position"]
    pulse_sortable = "position"


class StepInline(admin.TabularInline):
    model = Step
    extra = 1
    pulse_sortable = "position"


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Event)
class EventAdmin(PulseModelAdmin):
    list_display = ["title", "timestamp", "owner"]
    search_fields = ["title"]
    pulse_export_fields = ["title", "timestamp", "owner", "missing_attr"]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(owner=request.user)

    @admin.display(description="Missing")
    def missing_attr(self, obj):
        raise AttributeError("not available")


admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(User)
class PulseUserAdmin(PulseModelAdminMixin, UserAdmin):
    pass


admin.site.register(Group, GroupAdmin)

# A plain Django AdminSite to prove the skin works without PulseAdminSite.
plain_site = admin.AdminSite(name="plain")
plain_site.register(Customer, CustomerAdmin)
plain_site.register(Tag)


@admin.register(Voucher)
class VoucherAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if request.user.is_superuser else qs.filter(owner=request.user)

from django.contrib import admin
from .models import Debt, Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('customer_name', 'barber_name', 'service', 'scheduled_at', 'owner', 'is_completed')
    list_filter = ('is_completed', 'scheduled_at')
    search_fields = ('customer_name', 'barber_name', 'service', 'owner__email')


@admin.register(Debt)
class DebtAdmin(admin.ModelAdmin):
    list_display = ('customer_name', 'amount', 'phone', 'owner', 'due_date', 'is_paid')
    list_filter = ('is_paid', 'due_date')
    search_fields = ('customer_name', 'phone', 'owner__email')

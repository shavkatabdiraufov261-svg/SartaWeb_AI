from django.contrib import admin
from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'full_name', 'phone', 'shop_name')
    list_filter = ('role',)
    search_fields = ('user__email', 'full_name', 'phone', 'shop_name')


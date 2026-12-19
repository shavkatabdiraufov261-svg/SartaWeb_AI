from django.contrib import admin

from .models import BarberReview, SiteComment


@admin.register(BarberReview)
class BarberReviewAdmin(admin.ModelAdmin):
    list_display = ('barber', 'author', 'rating', 'updated_at')
    list_filter = ('rating',)
    search_fields = ('barber__full_name', 'author__email', 'text')


@admin.register(SiteComment)
class SiteCommentAdmin(admin.ModelAdmin):
    list_display = ('user', 'short', 'created_at')
    search_fields = ('user__email', 'text')

    @admin.display(description='Izoh')
    def short(self, obj):
        return obj.text[:60]

from django.urls import path

from . import views

urlpatterns = [
    path('mijoz/sartaroshxona/<int:shop_id>/baho/', views.submit_review, name='submit_review'),
    path('mijoz/baho/<int:pk>/ochirish/', views.delete_review, name='delete_review'),
    path('izohlar/', views.site_comments, name='site_comments'),
    path('izohlar/<int:pk>/ochirish/', views.delete_site_comment, name='delete_site_comment'),
]

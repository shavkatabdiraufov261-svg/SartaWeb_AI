from django.urls import path

from . import views

urlpatterns = [
    path('obuna/', views.subscribe, name='subscribe'),
    path('obuna/chek/<int:pk>/', views.receipt_image, name='receipt_image'),
    path('obuna/telegram-test/', views.telegram_test, name='telegram_test'),
]

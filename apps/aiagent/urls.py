from django.urls import path

from . import views

urlpatterns = [
    path('mijoz/ai/', views.chat_page, name='client_ai'),
    path('mijoz/ai/yuborish/', views.chat_api, name='client_ai_send'),
]

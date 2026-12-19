from django.urls import path
from . import views

urlpatterns = [
    # Eski manzillar (rol tanlashga yo'naltiradi)
    path('register/', views.role_chooser, name='register'),
    path('login/', views.role_chooser, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Sartarosh va Mijoz uchun alohida kirish / ro'yxatdan o'tish
    path('sartarosh/kirish/', views.barber_login, name='barber_login'),
    path('sartarosh/royxat/', views.barber_register, name='barber_register'),
    path('mijoz/kirish/', views.client_login, name='client_login'),
    path('mijoz/royxat/', views.client_register, name='client_register'),

    path('kabinet/', views.role_redirect, name='role_redirect'),
    path('rol/<str:role>/', views.set_role, name='set_role'),
]

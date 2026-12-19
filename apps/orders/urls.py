from django.urls import path
from . import client_views, pwa, views

urlpatterns = [
    path('manifest.webmanifest', pwa.manifest, name='pwa_manifest'),
    path('sw.js', pwa.service_worker, name='pwa_sw'),
    path('offline/', pwa.offline, name='pwa_offline'),
    path('ilova/', pwa.install_page, name='install_app'),
    path('', views.home, name='home'),
    # Sartarosh kabineti
    path('sartarosh/', views.barber_dashboard, name='barber_dashboard'),
    path('sartarosh/profil/', views.barber_profile, name='barber_profile'),
    path('sartarosh/profil/rasm/<int:pk>/delete/', views.delete_portfolio_photo, name='delete_portfolio_photo'),
    path('sartarosh/profil/video/<int:pk>/delete/', views.delete_portfolio_video, name='delete_portfolio_video'),
    path('sartarosh/statistika/', views.statistics, name='statistics'),
    path('sartarosh/mijozlar/', views.customers, name='customers'),
    path('sartarosh/mijozlar/add/', views.add_customer, name='add_customer'),
    path('sartarosh/mijozlar/<int:pk>/edit/', views.edit_customer, name='edit_customer'),
    path('sartarosh/mijozlar/<int:pk>/delete/', views.delete_customer, name='delete_customer'),
    path('order/<int:pk>/confirm/', views.confirm_order, name='confirm_order'),
    path('order/<int:pk>/cancel/', views.cancel_order, name='cancel_order'),

    # Mijoz kabineti
    path('mijoz/', client_views.client_dashboard, name='client_dashboard'),
    path('mijoz/sartaroshxona/<int:shop_id>/profil/', client_views.shop_detail, name='shop_detail'),
    path('mijoz/sartaroshxona/<int:shop_id>/', client_views.book_shop, name='book_shop'),

    path('add/', views.add_order, name='add_order'),
    path('order/<int:pk>/', views.order_detail, name='order_detail'),
    path('order/<int:pk>/edit/', views.edit_order, name='edit_order'),
    path('order/<int:pk>/delete/', views.delete_order, name='delete_order'),
    path('debts/add/', views.add_debt, name='add_debt'),
    path('debts/<int:pk>/', views.debt_detail, name='debt_detail'),
    path('debts/<int:pk>/edit/', views.edit_debt, name='edit_debt'),
    path('debts/<int:pk>/delete/', views.delete_debt, name='delete_debt'),
    path('debts/<int:pk>/toggle-paid/', views.toggle_debt_paid, name='toggle_debt_paid'),
]

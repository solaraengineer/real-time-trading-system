from django.urls import path

from logic import auth_views, views

urlpatterns = [
    path('', auth_views.dashboard_view, name='dashboard'),
    path('login/', auth_views.login_view, name='login'),
    path('register/', auth_views.register_view, name='register'),
    path('logout/', auth_views.logout_view, name='logout'),
    path('api/buy/', views.buy, name='buy'),
    path('api/sell/', views.sell, name='sell'),
    path('api/wallet/', views.wallet_info, name='wallet_info'),
    path('api/assets/', views.assets_list, name='assets_list'),
    path('api/transactions/', views.transactions_list, name='transactions_list'),
    path('api/transactions/export/', views.transactions_export, name='transactions_export'),
    path('api/transactions/<int:tx_id>/', views.transaction_detail, name='transaction_detail'),
    path('api/portfolio/', views.portfolio, name='portfolio'),
]

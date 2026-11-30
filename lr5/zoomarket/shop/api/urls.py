from django.urls import path, re_path

from . import views

urlpatterns = [
    path('auth/login/', views.login, name='api_login'),
    path('auth/logout/', views.logout, name='api_logout'),
    path('products/', views.product_list, name='api_products'),
    path('products/<int:product_id>/', views.product_detail, name='api_product'),
    path('cart/', views.cart_detail, name='api_cart'),
    path('cart/items/', views.cart_add, name='api_cart_add'),
    path('cart/items/<int:item_id>/', views.cart_item, name='api_cart_item'),
    path('orders/', views.orders, name='api_orders'),
    path('orders/<int:order_id>/', views.order_detail, name='api_order'),
    path('orders/<int:order_id>/status/', views.order_status, name='api_order_status'),
    path('statistics/', views.statistics, name='api_statistics'),
    re_path(r'^(?P<rest>.*)$', views.not_found, name='api_not_found'),
]

# shop/urls.py
from django.urls import include, path, re_path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Главная
    path('', views.index, name='index'),
    
    # О компании
    path('about/', views.about, name='about'),
    
    # Каталог товаров
    path('catalog/', views.catalog, name='catalog'),
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
    
    # Новости
    path('news/', views.news_list, name='news'),
    re_path(r'^news/(?P<article_id>\d+)/$', views.news_detail, name='news_detail'),
    
    # FAQ
    path('faq/', views.faq, name='faq'),
    
    # Контакты
    path('contacts/', views.contacts, name='contacts'),
    
    # Вакансии
    path('vacancies/', views.vacancies, name='vacancies'),
    
    # Отзывы
    path('reviews/', views.reviews, name='reviews'),
    path('reviews/add/', views.add_review, name='add_review'),
    
    # Промокоды
    path('promo/', views.promo_codes, name='promo_codes'),
    
    # Авторизация
    path('accounts/login/', auth_views.LoginView.as_view(
        template_name='shop/login.html'
    ), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(
        next_page='/',
    ), name='logout'),
    path('accounts/profile/', views.redirect_to_dashboard, name='profile'),
    path('accounts/register/', views.register_customer, name='register_customer'),
    
    # Личные кабинеты
    path('employee/dashboard/', views.employee_dashboard, name='employee_dashboard'),
    path('customer/dashboard/', views.customer_dashboard, name='customer_dashboard'),
    
    # Покупка
    path('purchase/<int:product_id>/', views.make_purchase, name='make_purchase'),
    
    # Статистика
    path('statistics/', views.statistics, name='statistics'),
    
    # Политика конфиденциальности
    path('privacy/', views.privacy_policy, name='privacy'),
     # API
    path('currency/', views.currency_rates, name='currency_rates'),
    path('weather/', views.weather, name='weather'),
    path('reviews/delete/<int:review_id>/', views.delete_review, name='delete_review'),
    path('reviews/edit/<int:review_id>/', views.edit_review, name='edit_review'),
    path('calendar/', views.calendar_view, name='calendar'),
    # Корзина
    path('cart/', views.cart_detail, name='cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/remove/<int:cart_item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/update/<int:cart_item_id>/<str:action>/', views.update_cart_quantity, name='update_cart_quantity'),

    # REST API (ЛР4)
    path('api/', include('shop.api.urls')),

    # Оформление заказа
    path('checkout/', views.checkout, name='checkout'),
    path('order/<int:order_id>/confirmation/', views.order_confirmation, name='order_confirmation'),

]
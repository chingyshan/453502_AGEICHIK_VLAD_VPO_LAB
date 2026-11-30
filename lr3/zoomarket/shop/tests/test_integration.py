import re
from datetime import date, timedelta
from decimal import Decimal

import pytest
import requests
import responses
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from shop.models import (
    Article, Cart, CartItem, Category, Customer, Order, OrderItem, Product,
    PromoCode, Review, Sale, Supplier, Supply,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

NBRB_URL = 'https://api.nbrb.by/exrates/rates?periodicity=0'
METEO_RE = re.compile(r'^https://api\.open-meteo\.com/v1/forecast.*')


def test_product_article_must_be_unique(product):
    with pytest.raises(IntegrityError), transaction.atomic():
        Product.objects.create(article=product.article, name='Дубль',
                               base_price=1, current_price=1)


def test_cart_item_unique_per_cart_and_product(customer_user, product):
    cart = Cart.objects.create(user=customer_user)
    CartItem.objects.create(cart=cart, product=product, quantity=1)

    with pytest.raises(IntegrityError), transaction.atomic():
        CartItem.objects.create(cart=cart, product=product, quantity=2)


def test_one_cart_per_user(customer_user):
    Cart.objects.create(user=customer_user)

    with pytest.raises(IntegrityError), transaction.atomic():
        Cart.objects.create(user=customer_user)


def test_stock_cannot_become_negative(product):
    product.stock = -1

    with pytest.raises(IntegrityError), transaction.atomic():
        product.save()


def test_promo_code_must_be_unique(promo):
    with pytest.raises(IntegrityError), transaction.atomic():
        PromoCode.objects.create(code=promo.code, discount_percent=5,
                                 valid_from=date(2026, 1, 1), valid_to=date(2026, 2, 1))


def test_deleting_product_keeps_order_item_snapshot(customer_user, product):
    order = Order.objects.create(user=customer_user, total_amount=Decimal('20'))
    item = OrderItem.objects.create(order=order, product=product,
                                    product_name=product.name, price=Decimal('10'), quantity=2)

    product.delete()

    item.refresh_from_db()
    assert item.product is None
    assert item.product_name == 'Корм для собак'
    assert item.total_cost() == Decimal('20')


def test_deleting_user_keeps_sale_with_null_buyer(customer_user, product):
    sale = Sale.objects.create(buyer=customer_user, product=product,
                               quantity=1, price_per_unit=Decimal('10'))

    customer_user.delete()

    sale.refresh_from_db()
    assert sale.buyer is None


def test_deleting_user_cascades_to_customer_and_cart(customer_user):
    Cart.objects.create(user=customer_user)

    customer_user.delete()

    assert not Customer.objects.exists()
    assert not Cart.objects.exists()


def test_customer_total_purchases_sums_sales_with_discount(customer_user, product, promo):
    Sale.objects.create(buyer=customer_user, product=product, quantity=2,
                        price_per_unit=Decimal('10'))
    Sale.objects.create(buyer=customer_user, product=product, quantity=1,
                        price_per_unit=Decimal('10'), promo_code=promo)

    assert customer_user.customer.total_purchases == Decimal('29.00')


def test_cart_totals_are_calculated_from_database_rows(customer_user, make_product):
    cart = Cart.objects.create(user=customer_user)
    CartItem.objects.create(cart=cart, product=make_product(price='2.50'), quantity=2)
    CartItem.objects.create(cart=cart, product=make_product(price='4.00'), quantity=3)

    assert cart.total_items() == 5
    assert cart.total_cost() == Decimal('17.00')


@pytest.fixture
def shop_items(db, make_product):
    toys = Category.objects.create(name='Игрушки')
    return {
        'cheap': make_product('Мячик', '3.00', cat=toys),
        'mid': make_product('Корм курица', '15.00'),
        'dear': make_product('Корм премиум', '50.00'),
    }


def names(response):
    return [p.name for p in response.context['products']]


@pytest.mark.parametrize('query, expected', [
    ({}, ['Корм курица', 'Корм премиум', 'Мячик']),                     # по имени
    ({'sort': 'price_asc'}, ['Мячик', 'Корм курица', 'Корм премиум']),
    ({'sort': 'price_desc'}, ['Корм премиум', 'Корм курица', 'Мячик']),
    ({'search': 'Корм'}, ['Корм курица', 'Корм премиум']),
    ({'search': 'F-001'}, ['Мячик']),                                  # по артикулу
    ({'min_price': '10'}, ['Корм курица', 'Корм премиум']),
    ({'max_price': '15'}, ['Корм курица', 'Мячик']),
    ({'min_price': '10', 'max_price': '20'}, ['Корм курица']),
    ({'min_price': '15', 'max_price': '15'}, ['Корм курица']),          # граница включена
    ({'search': 'нет такого'}, []),
    ({'min_price': 'abc', 'max_price': 'NaN'}, ['Корм курица', 'Корм премиум', 'Мячик']),
    ({'category': 'abc'}, ['Корм курица', 'Корм премиум', 'Мячик']),
])
def test_catalog_filters_and_sorting(client, shop_items, query, expected):
    response = client.get(reverse('catalog'), query)

    assert response.status_code == 200
    assert names(response) == expected


@pytest.mark.xfail(strict=True, reason='DEF-08: SQLite icontains не учитывает регистр кириллицы')
def test_catalog_search_is_case_insensitive_for_cyrillic(client, shop_items):
    response = client.get(reverse('catalog'), {'search': 'корм'})

    assert names(response) == ['Корм курица', 'Корм премиум']


def test_catalog_filters_by_category(client, shop_items):
    toys = shop_items['cheap'].category

    response = client.get(reverse('catalog'), {'category': toys.id})

    assert names(response) == ['Мячик']


def test_product_detail_shows_only_moderated_reviews_and_five_latest_supplies(
        client, product, customer_user):
    supplier = Supplier.objects.create(name='Опт', address='Минск', phone='+375 (29) 111-11-11')
    for day in range(1, 8):
        Supply.objects.create(product=product, supplier=supplier, quantity=1,
                              price_at_supply=Decimal('5'), supply_date=date(2026, 1, day))
    Review.objects.create(author=customer_user, product=product, rating=5,
                          text='ВИДИМЫЙ', is_moderated=True)
    Review.objects.create(author=customer_user, product=product, rating=1,
                          text='СКРЫТЫЙ', is_moderated=False)

    response = client.get(reverse('product_detail', args=[product.id]))

    assert [r.text for r in response.context['reviews']] == ['ВИДИМЫЙ']
    assert len(response.context['supplies']) == 5
    assert response.context['supplies'][0].supply_date == date(2026, 1, 7)


def test_product_detail_returns_404_for_unknown_product(client, db):
    assert client.get(reverse('product_detail', args=[9999])).status_code == 404


def test_news_list_hides_unpublished_articles(client, db):
    Article.objects.create(title='Опубликована', summary='s', content='c', is_published=True)
    Article.objects.create(title='Черновик', summary='s', content='c', is_published=False)

    response = client.get(reverse('news'))

    assert [a.title for a in response.context['articles']] == ['Опубликована']


def test_news_detail_of_published_article_is_available(client, db):
    article = Article.objects.create(title='Новость', summary='s', content='c')

    assert client.get(reverse('news_detail', args=[article.id])).status_code == 200


def test_promo_page_lists_only_current_codes(client, promo):
    today = timezone.now().date()
    PromoCode.objects.create(code='OLD', discount_percent=5,
                             valid_from=today - timedelta(days=10),
                             valid_to=today - timedelta(days=1))
    PromoCode.objects.create(code='OFF', discount_percent=5, is_active=False,
                             valid_from=today, valid_to=today + timedelta(days=1))

    response = client.get(reverse('promo_codes'))

    assert [c.code for c in response.context['promo_codes']] == ['SALE10']


VALID_REGISTRATION = {
    'username': 'newbie', 'email': 'n@test.by',
    'password1': 'Str0ng-Passw0rd!', 'password2': 'Str0ng-Passw0rd!',
    'phone': '+375 (33) 123-45-67', 'address': 'Минск', 'birth_date': '1995-05-15',
}


def test_registration_creates_user_customer_and_logs_in(client, db):
    response = client.post(reverse('register_customer'), VALID_REGISTRATION)

    assert response.status_code == 302
    assert response.url == reverse('customer_dashboard')
    customer = Customer.objects.get(user__username='newbie')
    assert customer.phone == '+375 (33) 123-45-67'
    assert client.get(reverse('customer_dashboard')).status_code == 200


@pytest.mark.parametrize('field, value', [
    ('phone', '+375 (28) 123-45-67'),
    ('phone', 'abc'),
    ('birth_date', '2015-01-01'),
    ('password2', 'другой-пароль'),
    ('password1', '123'),
    ('address', ''),
])
def test_registration_rejects_invalid_input_and_creates_nothing(client, db, field, value):
    data = dict(VALID_REGISTRATION, **{field: value})
    if field == 'password1':
        data['password2'] = value

    response = client.post(reverse('register_customer'), data)

    assert response.status_code == 200
    assert not User.objects.filter(username='newbie').exists()
    assert not Customer.objects.exists()


def test_registration_rejects_duplicate_username(client, customer_user):
    data = dict(VALID_REGISTRATION, username=customer_user.username)

    response = client.post(reverse('register_customer'), data)

    assert response.status_code == 200
    assert User.objects.filter(username=customer_user.username).count() == 1


def test_login_with_wrong_password_stays_on_form(client, customer_user):
    response = client.post(reverse('login'),
                           {'username': customer_user.username, 'password': 'wrong'})

    assert response.status_code == 200
    assert '_auth_user_id' not in client.session


def test_customer_dashboard_lists_own_sales_and_total(buyer_client, customer_user, product,
                                                      other_customer_user):
    Sale.objects.create(buyer=customer_user, product=product, quantity=2,
                        price_per_unit=Decimal('10'))
    Sale.objects.create(buyer=other_customer_user, product=product, quantity=5,
                        price_per_unit=Decimal('10'))

    response = buyer_client.get(reverse('customer_dashboard'))

    assert len(response.context['purchases']) == 1
    assert response.context['total_spent'] == Decimal('20.00')


@pytest.mark.parametrize('is_regular, expected', [
    (False, {'PUBLIC'}),
    (True, {'PUBLIC', 'VIP'}),
])
def test_customer_dashboard_shows_promos_matching_customer_type(
        buyer_client, customer_user, is_regular, expected):
    today = timezone.now().date()
    common = dict(discount_percent=5, valid_from=today, valid_to=today + timedelta(days=5))
    PromoCode.objects.create(code='PUBLIC', **common)
    PromoCode.objects.create(code='VIP', for_regular_customers_only=True, **common)
    Customer.objects.filter(user=customer_user).update(is_regular=is_regular)

    response = buyer_client.get(reverse('customer_dashboard'))

    assert {p.code for p in response.context['promos']} == expected


def test_employee_dashboard_aggregates_only_own_sales(login, employee_user, customer_user,
                                                      product):
    employee = employee_user.employee
    Sale.objects.create(buyer=customer_user, product=product, quantity=1,
                        price_per_unit=Decimal('10'), employee=employee)
    Sale.objects.create(buyer=customer_user, product=product, quantity=3,
                        price_per_unit=Decimal('10'))  # чужая продажа

    response = login(employee_user).get(reverse('employee_dashboard'))

    assert response.context['total_sales'] == 1
    assert response.context['total_revenue'] == Decimal('10.00')


def test_inactive_employee_cannot_open_dashboard(login, employee_user):
    employee_user.employee.is_active = False
    employee_user.employee.save()

    response = login(employee_user).get(reverse('employee_dashboard'))

    assert response.status_code == 302


def test_statistics_aggregates_sales_and_renders_charts(login, employee_user, customer_user,
                                                        make_product):
    popular, other = make_product('Хит'), make_product('Редкий')
    for _ in range(2):
        Sale.objects.create(buyer=customer_user, product=popular, quantity=1,
                            price_per_unit=Decimal('10'))
    Sale.objects.create(buyer=customer_user, product=other, quantity=1,
                        price_per_unit=Decimal('20'))

    response = login(employee_user).get(reverse('statistics'))

    assert response.status_code == 200
    assert response.context['total_revenue'] == Decimal('40.00')
    assert response.context['sales_stats']['total_count'] == 3
    assert response.context['popular_products'][0].name == 'Хит'
    assert len(response.context['chart1']) > 100 and len(response.context['chart2']) > 100


def test_statistics_works_on_empty_database(login, employee_user):
    response = login(employee_user).get(reverse('statistics'))

    assert response.status_code == 200
    assert response.context['total_revenue'] == 0


def test_direct_purchase_updates_stock_promo_and_creates_sale(
        buyer_client, product, promo, pickup_point):
    response = buyer_client.post(reverse('make_purchase', args=[product.id]), {
        'quantity': 3, 'pickup_point': pickup_point.id, 'promo_code': promo.code})

    assert response.status_code == 302
    product.refresh_from_db()
    promo.refresh_from_db()
    sale = Sale.objects.get()
    assert product.stock == 7
    assert promo.usage_count == 1
    assert sale.total_cost == Decimal('27.00')


@pytest.mark.parametrize('payload', [
    {'quantity': 0}, {'quantity': 11}, {'quantity': -2}, {'quantity': 'abc'}, {},
])
def test_direct_purchase_rejects_invalid_quantity(buyer_client, product, payload):
    response = buyer_client.post(reverse('make_purchase', args=[product.id]), payload)

    assert response.status_code == 200
    product.refresh_from_db()
    assert product.stock == 10
    assert not Sale.objects.exists()


def test_direct_purchase_with_unknown_promo_gives_no_discount(buyer_client, product):
    buyer_client.post(reverse('make_purchase', args=[product.id]),
                      {'quantity': 1, 'promo_code': 'NOPE'})

    assert Sale.objects.get().total_cost == Decimal('10.00')


def test_direct_purchase_with_expired_promo_gives_no_discount(buyer_client, product):
    PromoCode.objects.create(code='OLD', discount_percent=50,
                             valid_from=date(2020, 1, 1), valid_to=date(2020, 2, 1))

    buyer_client.post(reverse('make_purchase', args=[product.id]),
                      {'quantity': 1, 'promo_code': 'OLD'})

    assert Sale.objects.get().total_cost == Decimal('10.00')


@responses.activate
def test_currency_page_renders_rates_from_stubbed_nbrb(client, db):
    responses.add(responses.GET, NBRB_URL, json=[
        {'Cur_Abbreviation': 'USD', 'Cur_Name': 'Доллар США', 'Cur_Scale': 1,
         'Cur_OfficialRate': 3.2},
        {'Cur_Abbreviation': 'CHF', 'Cur_Name': 'Франк', 'Cur_Scale': 1,
         'Cur_OfficialRate': 3.5},
    ])

    response = client.get(reverse('currency_rates'))

    assert response.status_code == 200
    assert [r['Cur_Abbreviation'] for r in response.context['rates']] == ['USD']
    assert len(responses.calls) == 1
    assert responses.calls[0].request.req_kwargs['timeout'] == 5


@responses.activate
@pytest.mark.parametrize('stub', [
    {'body': requests.ConnectionError('нет сети')},
    {'body': requests.Timeout('таймаут')},
    {'body': 'не json', 'status': 200},
    {'body': 'oops', 'status': 500},
])
def test_currency_page_survives_nbrb_failures(client, db, stub):
    responses.add(responses.GET, NBRB_URL, **stub)

    response = client.get(reverse('currency_rates'))

    assert response.status_code == 200
    assert response.context['rates'] == []
    assert 'error' in response.context


@responses.activate
def test_weather_page_requests_selected_city_from_stubbed_service(client, db):
    responses.add(responses.GET, METEO_RE, json={
        'current': {'temperature_2m': 5.0, 'relative_humidity_2m': 70,
                    'wind_speed_10m': 3.0, 'weather_code': 0}})

    response = client.get(reverse('weather'), {'city': 'Vilnius'})

    assert response.status_code == 200
    assert response.context['weather']['description'].strip() == 'Ясно'
    sent = responses.calls[0].request
    assert 'latitude=54.69' in sent.url and 'longitude=25.28' in sent.url
    assert sent.req_kwargs['timeout'] == 5


@responses.activate
@pytest.mark.parametrize('stub', [
    {'status': 500, 'json': {}},
    {'status': 200, 'json': {'no': 'current'}},
    {'body': requests.ConnectionError('нет сети')},
])
def test_weather_page_survives_service_failures(client, db, stub):
    responses.add(responses.GET, METEO_RE, **stub)

    response = client.get(reverse('weather'))

    assert response.status_code == 200
    assert 'error' in response.context
    assert 'weather' not in response.context

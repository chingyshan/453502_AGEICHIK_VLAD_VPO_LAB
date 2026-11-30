"""Интеграционные тесты REST API (ЛР4). Postman-коллекция проверяет то же самое снаружи."""
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from shop.models import CartItem, Order, Product

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

PASSWORD = 'S3cret-pass!'
ORDER = {'customer_name': 'Иван', 'customer_phone': '+375 (29) 123-45-67'}


def api(user=None):
    client = APIClient()
    if user:
        token = client.post('/api/auth/login/', {'username': user.username,
                                                 'password': PASSWORD}).json()['token']
        client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
    return client


@pytest.fixture
def buyer_api(customer_user):
    return api(customer_user)


def test_login_returns_token_and_role(customer_user):
    response = APIClient().post('/api/auth/login/', {'username': 'buyer', 'password': PASSWORD})

    assert response.status_code == 200
    assert len(response.json()['token']) == 40
    assert response.json()['user'] == {'id': customer_user.id, 'username': 'buyer',
                                       'role': 'customer'}


@pytest.mark.parametrize('payload', [
    {'username': 'buyer', 'password': 'wrong'}, {'username': 'nobody', 'password': 'x'}, {},
])
def test_login_with_bad_credentials_is_rejected(customer_user, payload):
    response = APIClient().post('/api/auth/login/', payload)

    assert response.status_code == 400
    assert 'token' not in response.json()


def test_logout_invalidates_token(buyer_api):
    assert buyer_api.post('/api/auth/logout/').status_code == 204

    assert buyer_api.get('/api/cart/').status_code == 401


def test_product_list_is_public_and_has_expected_fields(product):
    response = APIClient().get('/api/products/')

    assert response.status_code == 200
    assert response.json() == [{'id': product.id, 'article': 'P-001', 'name': 'Корм для собак',
                                'category': 'Корма', 'price': '10.00', 'stock': 10}]


@pytest.mark.parametrize('query, expected', [
    ('?sort=price_desc', ['Дорогой', 'Средний', 'Дешёвый']),
    ('?min_price=5&max_price=20', ['Средний']),
    ('?search=Деш', ['Дешёвый']),
    ('?min_price=abc', ['Дешёвый', 'Дорогой', 'Средний']),
])
def test_product_list_filters(make_product, query, expected):
    make_product('Дешёвый', '1.00'), make_product('Средний', '10.00'), make_product('Дорогой', '99.00')

    names = [p['name'] for p in APIClient().get('/api/products/' + query).json()]

    assert names == expected


def test_product_detail_and_404(product):
    assert APIClient().get(f'/api/products/{product.id}/').json()['description'] == ''
    assert APIClient().get('/api/products/99999/').status_code == 404


def test_cart_requires_token(db):
    assert APIClient().get('/api/cart/').status_code == 401


def test_cart_is_forbidden_for_employee(employee_user):
    assert api(employee_user).get('/api/cart/').status_code == 403


def test_add_update_delete_cart_item(buyer_api, product):
    item = buyer_api.post('/api/cart/items/', {'product_id': product.id, 'quantity': 2}).json()
    assert item['quantity'] == 2 and item['total'] == '20.00'

    updated = buyer_api.patch(f"/api/cart/items/{item['id']}/", {'quantity': 3}, format='json')
    assert updated.json()['quantity'] == 3
    assert buyer_api.get('/api/cart/').json()['total_cost'] == '30.00'

    assert buyer_api.delete(f"/api/cart/items/{item['id']}/").status_code == 204
    assert buyer_api.get('/api/cart/').json()['items'] == []


@pytest.mark.parametrize('payload, code', [
    ({'quantity': 11}, 400), ({'quantity': 0}, 400), ({'quantity': 'abc'}, 400),
    ({'product_id': 99999}, 404),
])
def test_add_to_cart_rejects_invalid_data(buyer_api, product, payload, code):
    body = dict({'product_id': product.id, 'quantity': 1}, **payload)

    assert buyer_api.post('/api/cart/items/', body).status_code == code
    assert not CartItem.objects.exists()


def test_foreign_cart_item_is_hidden(buyer_api, login, other_customer_user, product):
    item = buyer_api.post('/api/cart/items/', {'product_id': product.id}).json()
    intruder = api(other_customer_user)

    assert intruder.patch(f"/api/cart/items/{item['id']}/", {'quantity': 5}).status_code == 404
    assert intruder.delete(f"/api/cart/items/{item['id']}/").status_code == 404
    assert CartItem.objects.get().quantity == 1


def test_create_order_from_cart(buyer_api, product, promo, pickup_point):
    buyer_api.post('/api/cart/items/', {'product_id': product.id, 'quantity': 2})

    response = buyer_api.post('/api/orders/', dict(ORDER, promo_code='SALE10',
                                                   pickup_point_id=pickup_point.id))

    body = response.json()
    assert response.status_code == 201
    assert (body['status'], body['total_amount'], body['promo_code']) == ('paid', '18.00', 'SALE10')
    assert body['items'][0]['quantity'] == 2
    product.refresh_from_db()
    assert product.stock == 8
    assert buyer_api.get('/api/cart/').json()['items'] == []


@pytest.mark.parametrize('payload', [
    {'customer_phone': 'abc'}, {'customer_name': ''}, {'customer_email': 'notmail'},
    {'pickup_point_id': 999},
])
def test_create_order_validates_input(buyer_api, product, payload):
    buyer_api.post('/api/cart/items/', {'product_id': product.id})

    response = buyer_api.post('/api/orders/', dict(ORDER, **payload))

    assert response.status_code == 400
    assert not Order.objects.exists()


def test_create_order_with_empty_cart(buyer_api):
    assert buyer_api.post('/api/orders/', ORDER).status_code == 400


def test_create_order_with_insufficient_stock_changes_nothing(buyer_api, product):
    buyer_api.post('/api/cart/items/', {'product_id': product.id, 'quantity': 3})
    Product.objects.filter(pk=product.pk).update(stock=1)

    response = buyer_api.post('/api/orders/', ORDER)

    assert response.status_code == 400
    assert not Order.objects.exists()
    assert CartItem.objects.get().quantity == 3


def test_foreign_order_is_hidden(buyer_api, other_customer_user, product):
    buyer_api.post('/api/cart/items/', {'product_id': product.id})
    order_id = buyer_api.post('/api/orders/', ORDER).json()['id']

    assert api(other_customer_user).get(f'/api/orders/{order_id}/').status_code == 404
    assert buyer_api.get(f'/api/orders/{order_id}/').status_code == 200


@pytest.fixture
def paid_order_id(buyer_api, product):
    buyer_api.post('/api/cart/items/', {'product_id': product.id, 'quantity': 2})
    return buyer_api.post('/api/orders/', ORDER).json()['id']


@pytest.mark.parametrize('chain, final', [
    (['completed'], 'completed'),
    (['cancelled'], 'cancelled'),
])
def test_admin_moves_order_by_allowed_transitions(admin_user, paid_order_id, chain, final):
    admin = api(admin_user)

    for new in chain:
        response = admin.patch(f'/api/orders/{paid_order_id}/status/', {'status': new})

    assert response.status_code == 200
    assert response.json()['status'] == final


def test_cancel_returns_stock(admin_user, paid_order_id, product):
    api(admin_user).patch(f'/api/orders/{paid_order_id}/status/', {'status': 'cancelled'})

    product.refresh_from_db()
    assert product.stock == 10


def test_forbidden_transition_is_rejected(admin_user, paid_order_id):
    admin = api(admin_user)
    admin.patch(f'/api/orders/{paid_order_id}/status/', {'status': 'completed'})

    response = admin.patch(f'/api/orders/{paid_order_id}/status/', {'status': 'pending'})

    assert response.status_code == 400
    assert Order.objects.get().status == 'completed'


def test_customer_cannot_change_status(buyer_api, paid_order_id):
    response = buyer_api.patch(f'/api/orders/{paid_order_id}/status/', {'status': 'completed'})

    assert response.status_code == 403


def test_statistics_only_for_staff(buyer_api, employee_user):
    assert buyer_api.get('/api/statistics/').status_code == 403
    response = api(employee_user).get('/api/statistics/')
    assert response.status_code == 200
    assert set(response.json()) == {'total_revenue', 'sales_count', 'average_check',
                                    'top_products', 'products_by_category'}


def test_unknown_endpoint_returns_json_404(db):
    response = APIClient().get('/api/unknown/')

    assert response.status_code == 404
    assert response.json() == {'detail': 'Ресурс API не найден.'}


def test_order_total_with_promo_is_decimal(buyer_api, product, promo):
    buyer_api.post('/api/cart/items/', {'product_id': product.id})

    total = buyer_api.post('/api/orders/', dict(ORDER, promo_code=promo.code)).json()['total_amount']

    assert Decimal(total) == Decimal('9.00')

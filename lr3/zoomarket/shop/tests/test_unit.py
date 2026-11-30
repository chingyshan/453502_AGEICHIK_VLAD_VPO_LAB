from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import pytest
import requests
from django.core.exceptions import ValidationError
from django.db import models as dj_models
from django.test import RequestFactory

from shop import views
from shop.forms import CustomerRegistrationForm, SaleForm
from shop.middleware import LoginRedirectMiddleware
from shop.models import (
    Cart, CartItem, Customer, Employee, OrderItem, Product, PromoCode, Sale,
    phone_validator,
)

pytestmark = pytest.mark.unit


def fixed_now(year, month, day):
    return datetime(year, month, day, 12, 0, tzinfo=dt_timezone.utc)


@pytest.mark.parametrize('phone', [
    '+375 (25) 123-45-67', '+375 (29) 123-45-67',
    '+375 (33) 123-45-67', '+375 (44) 123-45-67',
])
def test_phone_validator_accepts_belarus_operator_codes(phone):
    assert phone_validator(phone) is None


@pytest.mark.parametrize('phone', [
    '', '123', '375291234567', '+375 (28) 123-45-67', '+375 (99) 123-45-67',
    '+375 (29) 1234567', '+375 (29) 123-45-678', ' +375 (29) 123-45-67',
])
def test_phone_validator_rejects_malformed_numbers(phone):
    with pytest.raises(ValidationError):
        phone_validator(phone)


def make_promo(**kw):
    defaults = dict(code='X', discount_percent=10, is_active=True,
                    valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31),
                    usage_count=0, max_usage=1)
    defaults.update(kw)
    return PromoCode(**defaults)


@pytest.mark.parametrize('today, overrides, expected', [
    (date(2026, 6, 1), {}, True),
    (date(2026, 1, 1), {}, True),                       
    (date(2026, 12, 31), {}, True),                     
    (date(2025, 12, 31), {}, False),                    
    (date(2027, 1, 1), {}, False),                      
    (date(2026, 6, 1), {'is_active': False}, False),
    (date(2026, 6, 1), {'usage_count': 1, 'max_usage': 1}, False),   
    (date(2026, 6, 1), {'usage_count': 0, 'max_usage': 0}, False),
    (date(2026, 6, 1), {'usage_count': 4, 'max_usage': 5}, True),
])
def test_promo_can_be_used_depends_on_activity_dates_and_limit(today, overrides, expected):
    promo = make_promo(**overrides)
    with mock.patch('shop.models.timezone.now',
                    return_value=fixed_now(today.year, today.month, today.day)):
        assert promo.can_be_used() is expected


@pytest.mark.parametrize('model', [Employee, Customer])
@pytest.mark.parametrize('birth, today, expected_age', [
    (date(2000, 6, 15), date(2026, 6, 15), 26),   
    (date(2000, 6, 16), date(2026, 6, 15), 25),   
    (date(2000, 6, 14), date(2026, 6, 15), 26),
    (date(2008, 2, 29), date(2026, 2, 28), 17), 
])
def test_age_property_counts_full_years(model, birth, today, expected_age):
    person = model(birth_date=birth)
    with mock.patch('shop.models.timezone.now',
                    return_value=fixed_now(today.year, today.month, today.day)):
        assert person.age == expected_age


def test_cart_item_total_cost_is_price_times_quantity():
    item = CartItem(product=Product(current_price=Decimal('2.50')), quantity=4)
    assert item.total_cost() == Decimal('10.00')


def test_order_item_total_cost_uses_fixed_price():
    item = OrderItem(product_name='Корм', price=Decimal('3.00'), quantity=3)
    assert item.total_cost() == Decimal('9.00')


def test_cart_totals_sum_items_using_mocked_manager():
    items = [SimpleNamespace(quantity=2, total_cost=lambda: Decimal('5')),
             SimpleNamespace(quantity=3, total_cost=lambda: Decimal('7.5'))]
    manager = mock.Mock()
    manager.all.return_value = items
    cart = Cart()
    with mock.patch.object(Cart, 'items', manager, create=True):
        assert cart.total_items() == 5
        assert cart.total_cost() == Decimal('12.5')


def test_empty_cart_totals_are_zero():
    manager = mock.Mock()
    manager.all.return_value = []
    cart = Cart()
    with mock.patch.object(Cart, 'items', manager, create=True):
        assert cart.total_items() == 0
        assert cart.total_cost() == 0


@pytest.mark.parametrize('quantity, price, percent, active, expected', [
    (2, '10.00', None, True, '20.00'),           
    (2, '10.00', 10, True, '18.00'),            
    (1, '99.99', 100, True, '0.00'),             
    (3, '10.00', 50, False, '30.00'),            
])
def test_sale_save_calculates_total_with_discount(quantity, price, percent, active, expected):
    sale = Sale(quantity=quantity, price_per_unit=Decimal(price))
    if percent is not None:
        sale.promo_code = PromoCode(code='P', discount_percent=percent, is_active=active)

    with mock.patch.object(dj_models.Model, 'save') as parent_save:
        sale.save()

    parent_save.assert_called_once()
    assert sale.total_cost == Decimal(expected)


@pytest.mark.parametrize('quantity, valid', [
    (0, False), (1, True), (5, True), (6, False), (-1, False),
])
def test_sale_form_quantity_limits_follow_stock(quantity, valid):
    form = SaleForm({'quantity': quantity}, product=SimpleNamespace(stock=5))

    assert form.is_valid() is valid
    if not valid:
        assert 'quantity' in form.errors


def test_sale_form_sets_html_min_max_from_product_stock():
    form = SaleForm(product=SimpleNamespace(stock=7))

    assert form.fields['quantity'].widget.attrs == {'min': 1, 'max': 7}


@pytest.mark.parametrize('birth, valid', [
    (date(2008, 6, 15), True),    # ровно 18 лет сегодня
    (date(2008, 6, 16), False),   # 17 лет 364 дня
    (date(1990, 1, 1), True),
    (date(2020, 1, 1), False),
])
def test_registration_form_age_boundary(birth, valid):
    form = CustomerRegistrationForm()
    form.cleaned_data = {'birth_date': birth}
    fake_date = mock.Mock()
    fake_date.today.return_value = date(2026, 6, 15)

    with mock.patch('shop.forms.date', fake_date):
        if valid:
            assert form.clean_birth_date() == birth
        else:
            with pytest.raises(ValidationError):
                form.clean_birth_date()


@pytest.mark.parametrize('user, expected', [
    (SimpleNamespace(employee=SimpleNamespace(is_active=True)), True),
    (SimpleNamespace(employee=SimpleNamespace(is_active=False)), False),
    (SimpleNamespace(), False),
])
def test_is_employee_requires_active_employee_profile(user, expected):
    assert views.is_employee(user) is expected


@pytest.mark.parametrize('user, expected', [
    (SimpleNamespace(customer=object()), True),
    (SimpleNamespace(), False),
])
def test_is_customer_checks_customer_profile(user, expected):
    assert views.is_customer(user) is expected


@pytest.mark.parametrize('raw, expected', [
    ('10', Decimal('10')), ('0', Decimal('0')), ('12.5', Decimal('12.5')),
    ('-3', Decimal('-3')),
    (None, None), ('', None), ('abc', None), ('NaN', None), ('Infinity', None),
    ('1e999', None), ('100000000', None),
])
def test_parse_decimal_returns_number_or_none(raw, expected):
    assert views._parse_decimal(raw) == expected


def _middleware_request(path, authenticated, **attrs):
    return SimpleNamespace(
        path=path, user=SimpleNamespace(is_authenticated=authenticated, **attrs))


@pytest.mark.parametrize('attrs, target', [
    ({'employee': 1}, '/employee/dashboard/'),
    ({'customer': 1}, '/customer/dashboard/'),
    ({}, '/'),
])
def test_login_redirect_middleware_routes_by_role(attrs, target):
    get_response = mock.Mock()
    middleware = LoginRedirectMiddleware(get_response)

    response = middleware(_middleware_request('/accounts/profile/', True, **attrs))

    assert response.status_code == 302
    assert response.url == target
    get_response.assert_not_called()


@pytest.mark.parametrize('path, authenticated', [
    ('/catalog/', True), ('/accounts/profile/', False),
])
def test_login_redirect_middleware_passes_other_requests_through(path, authenticated):
    get_response = mock.Mock(return_value='RESPONSE')
    middleware = LoginRedirectMiddleware(get_response)
    request = _middleware_request(path, authenticated)

    assert middleware(request) == 'RESPONSE'
    get_response.assert_called_once_with(request)


def render_context(view, request, **kwargs):
    """Вызывает view с замоканным render и возвращает (template, context)."""
    with mock.patch('shop.views.render', return_value='OK') as fake_render:
        view(request, **kwargs)
    _, template, context = fake_render.call_args.args
    return template, context


def test_currency_rates_keeps_only_main_currencies_and_sets_timeout():
    response = mock.Mock()
    response.json.return_value = [
        {'Cur_Abbreviation': code, 'Cur_OfficialRate': 1}
        for code in ('USD', 'EUR', 'RUB', 'PLN', 'JPY')]
    request = RequestFactory().get('/currency/')

    with mock.patch('shop.views.requests.get', return_value=response) as get:
        template, context = render_context(views.currency_rates, request)

    assert template == 'shop/currency_rates.html'
    assert [r['Cur_Abbreviation'] for r in context['rates']] == ['USD', 'EUR', 'RUB']
    assert get.call_args.kwargs['timeout'] == views.EXTERNAL_API_TIMEOUT


@pytest.mark.parametrize('error', [
    requests.ConnectionError('нет сети'), requests.Timeout('таймаут'), ValueError('bad json'),
])
def test_currency_rates_reports_error_when_service_fails(error):
    request = RequestFactory().get('/currency/')

    with mock.patch('shop.views.requests.get', side_effect=error):
        _, context = render_context(views.currency_rates, request)

    assert context['rates'] == []
    assert 'Не удалось загрузить курсы валют' in context['error']


def weather_response(status=200, payload=None):
    response = mock.Mock(status_code=status)
    response.json.return_value = payload if payload is not None else {
        'current': {'temperature_2m': -3.5, 'relative_humidity_2m': 80,
                    'wind_speed_10m': 4.2, 'weather_code': 71}}
    return response


def test_weather_maps_weather_code_to_description():
    request = RequestFactory().get('/weather/', {'city': 'Warsaw'})

    with mock.patch('shop.views.requests.get', return_value=weather_response()) as get:
        _, context = render_context(views.weather, request)

    assert context['weather']['city'] == 'Warsaw'
    assert context['weather']['temp'] == -3.5
    assert context['weather']['description'].strip() == 'Небольшой снег'
    assert 'latitude=52.23' in get.call_args.args[0]
    assert get.call_args.kwargs['timeout'] == views.EXTERNAL_API_TIMEOUT


def test_weather_unknown_city_falls_back_to_minsk_coordinates():
    request = RequestFactory().get('/weather/', {'city': 'Atlantis'})

    with mock.patch('shop.views.requests.get', return_value=weather_response()) as get:
        render_context(views.weather, request)

    assert 'latitude=53.9' in get.call_args.args[0]


def test_weather_unknown_code_gets_default_description():
    payload = {'current': {'temperature_2m': 1, 'relative_humidity_2m': 1,
                           'wind_speed_10m': 1, 'weather_code': 999}}
    request = RequestFactory().get('/weather/')

    with mock.patch('shop.views.requests.get',
                    return_value=weather_response(payload=payload)):
        _, context = render_context(views.weather, request)

    assert context['weather']['description'] == 'Неизвестно'


@pytest.mark.parametrize('status, payload', [
    (500, {'reason': 'oops'}), (200, {}), (200, {'error': True}),
])
def test_weather_shows_error_for_bad_service_answer(status, payload):
    request = RequestFactory().get('/weather/')

    with mock.patch('shop.views.requests.get',
                    return_value=weather_response(status, payload)):
        _, context = render_context(views.weather, request)

    assert 'weather' not in context
    assert 'Не удалось загрузить погоду' in context['error']


def test_weather_shows_error_when_request_raises():
    request = RequestFactory().get('/weather/')

    with mock.patch('shop.views.requests.get', side_effect=requests.Timeout('slow')):
        _, context = render_context(views.weather, request)

    assert context['error'].startswith('Ошибка:')


@pytest.mark.parametrize('query, expected', [
    ({}, (2026, 10)),                              # по умолчанию — «сейчас»
    ({'year': '2025', 'month': '2'}, (2025, 2)),
    ({'month': '12'}, (2026, 12)),
    ({'month': '0'}, (2026, 10)),                  # граница: ниже диапазона
    ({'month': '13'}, (2026, 10)),                 # граница: выше диапазона
    ({'month': 'abc'}, (2026, 10)),
    ({'year': '0', 'month': '5'}, (2026, 10)),
    ({'year': 'x'}, (2026, 10)),
])
def test_calendar_view_normalizes_year_and_month(query, expected):
    request = RequestFactory().get('/calendar/', query)

    with mock.patch('shop.views.timezone.now', return_value=fixed_now(2026, 10, 11)):
        _, context = render_context(views.calendar_view, request)

    assert (context['year'], context['month']) == expected


@pytest.mark.parametrize('month, prev, nxt', [
    (1, (2025, 12), (2026, 2)), (12, (2026, 11), (2027, 1)), (6, (2026, 5), (2026, 7)),
])
def test_calendar_view_neighbour_months_wrap_over_year(month, prev, nxt):
    request = RequestFactory().get('/calendar/', {'year': '2026', 'month': str(month)})

    with mock.patch('shop.views.timezone.now', return_value=fixed_now(2026, 10, 11)):
        _, context = render_context(views.calendar_view, request)

    assert (context['prev_year'], context['prev_month']) == prev
    assert (context['next_year'], context['next_month']) == nxt


def test_calendar_view_uses_russian_month_name():
    request = RequestFactory().get('/calendar/', {'year': '2026', 'month': '3'})

    with mock.patch('shop.views.timezone.now', return_value=fixed_now(2026, 10, 11)):
        _, context = render_context(views.calendar_view, request)

    assert context['month_name'] == 'Март'

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from shop.models import (
    Cart, CartItem, Category, Customer, Order, OrderItem, PromoCode, Review, Sale,
)

pytestmark = [pytest.mark.scenario, pytest.mark.django_db]

CHECKOUT_DATA = {'customer_name': 'Иван Петров',
                 'customer_phone': '+375 (29) 123-45-67',
                 'customer_email': 'ivan@test.by', 'comment': 'после 18:00'}


def add_to_cart(client, product, times=1):
    for _ in range(times):
        client.get(reverse('add_to_cart', args=[product.id]))


def checkout(client, **extra):
    return client.post(reverse('checkout'), dict(CHECKOUT_DATA, **extra))


def admin_change_order(admin_client, order, **changes):
    """Сохраняет заказ через форму админки (как это делает администратор в браузере)."""
    url = reverse('admin:shop_order_change', args=[order.pk])
    page = admin_client.get(url)
    assert page.status_code == 200
    data = {}
    for bound in page.context['adminform'].form:
        value = bound.value()
        data[bound.html_name] = '' if value is None else value
    for inline in page.context['inline_admin_formsets']:
        formset = inline.formset
        for bound in formset.management_form:
            data[bound.html_name] = bound.value()
        for form in formset.forms:
            for bound in form:
                value = bound.value()
                data[bound.html_name] = '' if value is None else value
    data.update(changes)
    return admin_client.post(url, data)


@pytest.fixture
def admin_client_logged(login, admin_user):
    return login(admin_user)


@pytest.fixture
def paid_order(buyer_client, product):
    add_to_cart(buyer_client, product, times=2)
    checkout(buyer_client)
    return Order.objects.get()


def test_full_purchase_flow_from_catalog_to_paid_order(
        buyer_client, customer_user, product, promo, pickup_point):
    assert product in buyer_client.get(reverse('catalog')).context['products']

    add_to_cart(buyer_client, product, times=2)
    item = CartItem.objects.get()
    assert item.quantity == 2

    buyer_client.get(reverse('update_cart_quantity', args=[item.id, 'increase']))
    item.refresh_from_db()
    assert item.quantity == 3
    cart_page = buyer_client.get(reverse('cart'))
    assert cart_page.context['total_cost'] == Decimal('30.00')

    response = checkout(buyer_client, promo_code=promo.code, pickup_point=pickup_point.id)

    order = Order.objects.get()
    assert response.status_code == 302
    assert response.url == reverse('order_confirmation', args=[order.id])
    assert order.status == 'paid' and order.paid_at is not None
    assert order.total_amount == Decimal('27.00')
    assert order.promo_code == promo and order.pickup_point == pickup_point
    assert order.user == customer_user
    line = order.items.get()
    assert (line.product_name, line.price, line.quantity) == ('Корм для собак', Decimal('10.00'), 3)
    product.refresh_from_db()
    promo.refresh_from_db()
    assert product.stock == 7
    assert promo.usage_count == 1
    assert not CartItem.objects.exists()

    confirmation = buyer_client.get(response.url)
    assert confirmation.status_code == 200
    assert confirmation.context['order'] == order


def test_order_keeps_price_snapshot_after_product_price_change(buyer_client, product):
    add_to_cart(buyer_client, product)
    checkout(buyer_client)
    product.current_price = Decimal('99.00')
    product.save()

    item = OrderItem.objects.get()

    assert item.price == Decimal('10.00')
    assert item.total_cost() == Decimal('10.00')


def test_cart_quantity_decrease_to_zero_removes_item(buyer_client, product):
    add_to_cart(buyer_client, product)
    item = CartItem.objects.get()

    buyer_client.get(reverse('update_cart_quantity', args=[item.id, 'decrease']))

    assert not CartItem.objects.exists()


def test_cart_quantity_cannot_exceed_stock(buyer_client, make_product):
    product = make_product(stock=2)
    add_to_cart(buyer_client, product, times=5)

    item = CartItem.objects.get()
    buyer_client.get(reverse('update_cart_quantity', args=[item.id, 'increase']))
    item.refresh_from_db()

    assert item.quantity == 2


def test_remove_from_cart_deletes_only_selected_item(buyer_client, make_product):
    keep, drop = make_product('Оставить'), make_product('Удалить')
    add_to_cart(buyer_client, keep)
    add_to_cart(buyer_client, drop)
    drop_item = CartItem.objects.get(product=drop)

    buyer_client.get(reverse('remove_from_cart', args=[drop_item.id]))

    assert [i.product for i in CartItem.objects.all()] == [keep]


def test_user_cannot_modify_foreign_cart_item(login, other_customer_user, buyer_client, product):
    add_to_cart(buyer_client, product)
    item = CartItem.objects.get()
    intruder = login(other_customer_user)

    intruder.get(reverse('update_cart_quantity', args=[item.id, 'increase']))
    intruder.get(reverse('remove_from_cart', args=[item.id]))

    item.refresh_from_db()
    assert item.quantity == 1


def test_new_order_object_starts_in_pending_state(customer_user):
    order = Order.objects.create(user=customer_user, total_amount=Decimal('5'))

    assert order.status == 'pending'
    assert order.paid_at is None


def test_checkout_moves_order_from_pending_to_paid(buyer_client, product):
    add_to_cart(buyer_client, product)

    checkout(buyer_client)

    assert Order.objects.get().status == 'paid'


def test_admin_completes_paid_order(paid_order, admin_client_logged, buyer_client):
    response = admin_change_order(admin_client_logged, paid_order, status='completed')

    paid_order.refresh_from_db()
    assert response.status_code == 302
    assert paid_order.status == 'completed'
    page = buyer_client.get(reverse('order_confirmation', args=[paid_order.id]))
    assert page.context['order'].status == 'completed'


def test_admin_cancels_paid_order(paid_order, admin_client_logged):
    admin_change_order(admin_client_logged, paid_order, status='cancelled')

    paid_order.refresh_from_db()
    assert paid_order.status == 'cancelled'


def test_full_lifecycle_pending_paid_completed(buyer_client, product, admin_client_logged):
    add_to_cart(buyer_client, product)
    checkout(buyer_client)
    order = Order.objects.get()
    assert order.status == 'paid'

    admin_change_order(admin_client_logged, order, status='completed')

    order.refresh_from_db()
    assert order.status == 'completed'


@pytest.mark.xfail(strict=True, reason='DEF-07: при отмене остатки не возвращаются на склад')
def test_cancelling_paid_order_returns_goods_to_stock(paid_order, admin_client_logged, product):
    admin_change_order(admin_client_logged, paid_order, status='cancelled')

    product.refresh_from_db()
    assert product.stock == 10


@pytest.mark.xfail(strict=True, reason='DEF-07: админка допускает недопустимые переходы')
def test_completed_order_cannot_return_to_pending(paid_order, admin_client_logged):
    admin_change_order(admin_client_logged, paid_order, status='completed')

    admin_change_order(admin_client_logged, paid_order, status='pending')

    paid_order.refresh_from_db()
    assert paid_order.status == 'completed'


def test_checkout_with_empty_cart_redirects_to_catalog(buyer_client):
    response = checkout(buyer_client)

    assert response.status_code == 302
    assert response.url == reverse('catalog')
    assert not Order.objects.exists()


@pytest.mark.parametrize('missing', ['customer_name', 'customer_phone'])
def test_checkout_requires_name_and_phone(buyer_client, product, missing):
    add_to_cart(buyer_client, product)
    data = dict(CHECKOUT_DATA, **{missing: ''})

    response = buyer_client.post(reverse('checkout'), data)

    assert response.status_code == 302
    assert not Order.objects.exists()
    assert CartItem.objects.count() == 1


@pytest.mark.parametrize('code', ['NOPE', 'EXPIRED', 'EXHAUSTED'])
def test_checkout_with_unusable_promo_creates_order_without_discount(
        buyer_client, product, code):
    today = timezone.now().date()
    PromoCode.objects.create(code='EXPIRED', discount_percent=50,
                             valid_from=today - timedelta(days=9),
                             valid_to=today - timedelta(days=1))
    PromoCode.objects.create(code='EXHAUSTED', discount_percent=50, max_usage=1,
                             usage_count=1, valid_from=today,
                             valid_to=today + timedelta(days=9))
    add_to_cart(buyer_client, product)

    checkout(buyer_client, promo_code=code)

    assert Order.objects.get().total_amount == Decimal('10.00')


def test_checkout_get_shows_form_with_cart_total(buyer_client, product):
    add_to_cart(buyer_client, product, times=2)

    response = buyer_client.get(reverse('checkout'))

    assert response.status_code == 200
    assert response.context['total_cost'] == Decimal('20.00')


def test_foreign_order_confirmation_is_denied(login, other_customer_user, paid_order):
    response = login(other_customer_user).get(
        reverse('order_confirmation', args=[paid_order.id]))

    assert response.status_code == 302
    assert response.url == reverse('index')


def test_superuser_can_open_any_order_confirmation(admin_client_logged, paid_order):
    response = admin_client_logged.get(reverse('order_confirmation', args=[paid_order.id]))

    assert response.status_code == 200


def test_unknown_order_confirmation_returns_404(buyer_client):
    assert buyer_client.get(reverse('order_confirmation', args=[999])).status_code == 404


def test_employee_cannot_use_cart(login, employee_user, product):
    client = login(employee_user)

    client.get(reverse('add_to_cart', args=[product.id]))

    assert not CartItem.objects.exists()


def test_out_of_stock_product_is_not_added_to_cart(buyer_client, make_product):
    product = make_product(stock=0)

    add_to_cart(buyer_client, product)

    assert not CartItem.objects.exists()


def test_review_lifecycle_create_moderate_edit_delete(
        buyer_client, login, admin_user, customer_user, product):
    client_for_public = login(customer_user)

    # 1. создание: отзыв ждёт модерации и не виден публично
    buyer_client.post(reverse('add_review'),
                      {'product': product.id, 'rating': 5, 'text': 'Отлично'})
    review = Review.objects.get()
    assert review.is_moderated is False
    assert list(client_for_public.get(reverse('reviews')).context['reviews']) == []

    # 2. модерация администратором: отзыв опубликован
    review.is_moderated = True
    review.save()
    assert list(client_for_public.get(reverse('reviews')).context['reviews']) == [review]

    # 3. правка автором: отзыв снова скрыт до модерации
    buyer_client.post(reverse('edit_review', args=[review.id]),
                      {'product': product.id, 'rating': 4, 'text': 'Нормально'})
    review.refresh_from_db()
    assert (review.rating, review.text, review.is_moderated) == (4, 'Нормально', False)
    assert list(client_for_public.get(reverse('reviews')).context['reviews']) == []

    # 4. удаление автором
    buyer_client.post(reverse('delete_review', args=[review.id]))
    assert not Review.objects.exists()


@pytest.mark.parametrize('payload', [
    {'product': '', 'rating': 9, 'text': 'x'},
    {'product': '', 'rating': 5, 'text': ''},
    {'product': '', 'rating': '', 'text': 'x'},
])
def test_review_creation_rejects_invalid_data(buyer_client, payload):
    response = buyer_client.post(reverse('add_review'), payload)

    assert response.status_code == 200
    assert not Review.objects.exists()


@pytest.mark.parametrize('route', ['edit_review', 'delete_review'])
def test_user_cannot_change_foreign_review(login, other_customer_user, customer_user,
                                           product, route):
    review = Review.objects.create(author=customer_user, product=product,
                                   rating=3, text='Чужой')
    intruder = login(other_customer_user)

    intruder.post(reverse(route, args=[review.id]),
                  {'product': product.id, 'rating': 1, 'text': 'взлом'})

    review.refresh_from_db()
    assert review.text == 'Чужой'


def test_direct_purchase_is_visible_in_dashboard_and_statistics(
        buyer_client, login, employee_user, customer_user, product):
    buyer_client.post(reverse('make_purchase', args=[product.id]), {'quantity': 4})

    dashboard = buyer_client.get(reverse('customer_dashboard'))
    stats = login(employee_user).get(reverse('statistics'))

    assert dashboard.context['total_spent'] == Decimal('40.00')
    assert stats.context['total_revenue'] == Decimal('40.00')
    assert Sale.objects.get().buyer == customer_user


PROTECTED = ['cart', 'checkout', 'customer_dashboard', 'employee_dashboard',
             'add_review', 'statistics']


@pytest.mark.parametrize('route', PROTECTED)
def test_guest_is_redirected_to_login_from_protected_pages(client, db, route):
    response = client.get(reverse(route))

    assert response.status_code == 302
    assert response.url.startswith(reverse('login'))


def test_customer_cannot_open_employee_dashboard(buyer_client):
    assert buyer_client.get(reverse('employee_dashboard')).status_code == 302


def test_employee_cannot_open_customer_dashboard(login, employee_user):
    assert login(employee_user).get(reverse('customer_dashboard')).status_code == 302


def test_login_redirects_to_role_specific_dashboard(client, employee_user):
    response = client.post(reverse('login'),
                           {'username': 'staff', 'password': 'S3cret-pass!'}, follow=True)

    assert response.redirect_chain[-1][0] == reverse('employee_dashboard')


def test_logout_requires_post_and_ends_session(buyer_client):
    assert buyer_client.get(reverse('logout')).status_code == 405
    assert buyer_client.post(reverse('logout')).status_code == 302

    assert buyer_client.get(reverse('cart')).status_code == 302


@pytest.mark.xfail(strict=True, reason='DEF-01: HTTP 500 и осиротевший заказ при нехватке остатка')
def test_checkout_with_insufficient_stock_is_rejected_atomically(
        buyer_client, product, make_product):
    add_to_cart(buyer_client, product, times=3)
    product.stock = 1                                  # остаток уменьшился после добавления
    product.save()
    buyer_client.raise_request_exception = False

    response = checkout(buyer_client)

    assert response.status_code < 500
    assert not Order.objects.exists()


@pytest.mark.xfail(strict=True, reason='DEF-02: не проверяется min_order_amount')
def test_promo_is_not_applied_below_minimum_order_amount(buyer_client, product):
    today = timezone.now().date()
    PromoCode.objects.create(code='MIN100', discount_percent=10, min_order_amount=100,
                             valid_from=today, valid_to=today + timedelta(days=5))
    add_to_cart(buyer_client, product)

    checkout(buyer_client, promo_code='MIN100')

    assert Order.objects.get().total_amount == Decimal('10.00')


@pytest.mark.xfail(strict=True, reason='DEF-02: max_discount не ограничивает скидку')
def test_promo_discount_is_capped_by_max_discount(buyer_client, make_product):
    today = timezone.now().date()
    expensive = make_product(price='100.00')
    PromoCode.objects.create(code='CAP5', discount_percent=50, max_discount=Decimal('5'),
                             valid_from=today, valid_to=today + timedelta(days=5))
    add_to_cart(buyer_client, expensive)

    checkout(buyer_client, promo_code='CAP5')

    assert Order.objects.get().total_amount == Decimal('95.00')


@pytest.mark.xfail(strict=True, reason='DEF-02: промокод для постоянных применяется всем')
def test_regular_only_promo_is_not_applied_to_ordinary_customer(buyer_client, product):
    today = timezone.now().date()
    PromoCode.objects.create(code='VIP', discount_percent=20,
                             for_regular_customers_only=True,
                             valid_from=today, valid_to=today + timedelta(days=5))
    add_to_cart(buyer_client, product)

    checkout(buyer_client, promo_code='VIP')

    assert Order.objects.get().total_amount == Decimal('10.00')


@pytest.mark.xfail(strict=True, reason='DEF-02: ограничение промокода по категориям не учитывается')
def test_category_promo_is_not_applied_to_other_category(buyer_client, make_product):
    today = timezone.now().date()
    beds = Category.objects.create(name='Клетки и переноски')
    bed = make_product('Лежак для собак', price='55.00', cat=beds)
    promo = PromoCode.objects.create(code='DOG25', discount_percent=10,
                                     valid_from=today, valid_to=today + timedelta(days=5))
    promo.categories.add(Category.objects.get(name='Корма'))
    add_to_cart(buyer_client, bed)

    checkout(buyer_client, promo_code='DOG25')

    assert Order.objects.get().total_amount == Decimal('55.00')


@pytest.mark.xfail(strict=True, reason='DEF-04: статистика доступна покупателю')
def test_customer_cannot_open_statistics(buyer_client):
    assert buyer_client.get(reverse('statistics')).status_code in (302, 403)


@pytest.mark.xfail(strict=True, reason='DEF-05: изменение данных по GET')
def test_review_deletion_by_get_is_not_allowed(buyer_client, customer_user, product):
    review = Review.objects.create(author=customer_user, product=product, rating=3, text='x')

    response = buyer_client.get(reverse('delete_review', args=[review.id]))

    assert response.status_code == 405


@pytest.mark.xfail(strict=True, reason='DEF-03: заказ из корзины не виден в кабинете')
def test_cart_order_is_counted_in_customer_total(buyer_client, customer_user, product):
    add_to_cart(buyer_client, product)
    checkout(buyer_client)

    total = Customer.objects.get(user=customer_user).total_purchases

    assert total == Decimal('10.00')

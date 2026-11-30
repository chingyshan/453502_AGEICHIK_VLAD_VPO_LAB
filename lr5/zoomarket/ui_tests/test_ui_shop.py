"""UI-сценарии через браузер.

Каждый тест: свои данные → действия через Page Object → явные ожидания.
"""
from decimal import Decimal

import pytest
from playwright.sync_api import expect

from ui_tests.pages import (
    AddReviewPage, CartPage, CatalogPage, CheckoutPage, LoginPage, OrderPage, RegisterPage,
    ReviewsPage,
)

pytestmark = pytest.mark.ui


def test_registration_opens_customer_dashboard(page, app_url, transactional_db):
    register = RegisterPage(page, app_url).open()

    register.register(username='ui_new_user', email='new@ui.by', password1='Str0ng-Passw0rd!',
                      password2='Str0ng-Passw0rd!', phone='+375 (44) 765-43-21',
                      address='Минск, ул. Новая 1', birth_date='1995-05-15')

    register.expect_path('/customer/dashboard/')
    register.expect_message('Регистрация успешна')


def test_login_with_wrong_password_shows_error(page, app_url, make_customer):
    user = make_customer()
    login = LoginPage(page, app_url).open()

    login.login(user.username, 'wrong-password')

    expect(login.form).to_contain_text('правильные имя пользователя и пароль')
    login.expect_path('/accounts/login/')


def test_guest_is_sent_to_login_from_cart(page, app_url, transactional_db):
    CartPage(page, app_url).open()

    expect(page).to_have_url(f'{app_url}/accounts/login/?next=/cart/')


def test_catalog_search_and_sort_by_price_desc(page, app_url, make_product):
    make_product('Корм мясной', '7.00'), make_product('Корм рыбный', '12.00')
    make_product('Игрушка мяч', '3.00')
    catalog = CatalogPage(page, app_url).open()

    catalog.search('Корм', sort='price_desc')

    expect(catalog.rows).to_have_count(2)
    assert catalog.prices() == [Decimal('12.00'), Decimal('7.00')]


def test_add_to_cart_and_increase_quantity(page, app_url, make_customer, make_product, logged_in):
    product = make_product('Корм для кошек', '5.00', stock=10)
    logged_in(make_customer())
    CatalogPage(page, app_url).open().add_to_cart(product.article)
    cart = CartPage(page, app_url).open()

    cart.increase(product.name)

    expect(cart.quantity(product.name)).to_have_text('2')
    expect(cart.total).to_contain_text('10,00 BYN')


def test_quantity_cannot_exceed_stock(page, app_url, make_customer, make_product, logged_in):
    product = make_product('Последний мешок', '20.00', stock=1)
    logged_in(make_customer())
    CatalogPage(page, app_url).open().add_to_cart(product.article)
    cart = CartPage(page, app_url).open()

    cart.increase(product.name)

    cart.expect_message('Достигнуто максимальное количество')
    expect(cart.quantity(product.name)).to_have_text('1')


def test_full_purchase_with_promo_code(page, app_url, make_customer, make_product, make_promo,
                                       pickup_point, logged_in):
    product = make_product('Корм для собак', '10.00', stock=5)
    make_promo('UI10', 10)
    logged_in(make_customer())
    CatalogPage(page, app_url).open().add_to_cart(product.article)
    CartPage(page, app_url).open().go_to_checkout()

    CheckoutPage(page, app_url).place_order(name='Иван Петров', phone='+375 (29) 123-45-67',
                                            email='ivan@ui.by', promo='UI10')

    order = OrderPage(page, app_url)
    expect(order.heading).to_be_visible()
    expect(order.status).to_contain_text('Оплачен')
    expect(order.total).to_contain_text('9,00 BYN')
    order.expect_message('Промокод UI10 применен')
    product.refresh_from_db()
    assert product.stock == 4


def test_checkout_with_empty_phone_is_blocked(page, app_url, make_customer, make_product,
                                              logged_in):
    from shop.models import Order
    product = make_product()
    logged_in(make_customer())
    CatalogPage(page, app_url).open().add_to_cart(product.article)
    checkout = CheckoutPage(page, app_url).open()

    checkout.place_order(name='Иван', phone='')

    # браузер не отправляет форму: поле телефона обязательное (атрибут required)
    expect(checkout.phone).to_be_focused()
    assert checkout.phone.evaluate('e => e.validity.valueMissing')
    checkout.expect_path('/checkout/')
    assert not Order.objects.exists()


def test_new_review_is_hidden_until_moderation(page, app_url, make_customer, make_product,
                                               logged_in):
    product = make_product('Корм с отзывом')
    logged_in(make_customer())
    add = AddReviewPage(page, app_url).open()

    add.add(product.name, 'Отличный корм, кот доволен', rating=5)

    add.expect_message('будет опубликован после модерации')
    reviews = ReviewsPage(page, app_url).open()
    expect(reviews.content).not_to_contain_text('Отличный корм, кот доволен')


@pytest.mark.xfail(strict=True, reason='DEF-04: статистика доступна покупателю')
def test_customer_cannot_open_statistics(page, app_url, make_customer, logged_in):
    logged_in(make_customer())

    page.goto(f'{app_url}/statistics/')

    expect(page).not_to_have_url(f'{app_url}/statistics/', timeout=2000)

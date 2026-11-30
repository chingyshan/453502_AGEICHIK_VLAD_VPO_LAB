"""Общие фикстуры. Каждая фикстура функциональная: тесты независимы друг от друга."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.utils import timezone

from shop.models import (
    Category, Customer, Employee, PickupPoint, Product, PromoCode,
)

PASSWORD = 'S3cret-pass!'


@pytest.fixture
def category(db):
    return Category.objects.create(name='Корма')


@pytest.fixture
def product(db, category):
    return Product.objects.create(
        article='P-001', name='Корм для собак',
        base_price=Decimal('10.00'), current_price=Decimal('10.00'),
        stock=10, category=category,
    )


@pytest.fixture
def make_product(db, category):
    """Фабрика товаров с уникальным артикулом."""
    counter = {'n': 0}

    def _make(name='Товар', price='10.00', stock=10, cat=None):
        counter['n'] += 1
        return Product.objects.create(
            article=f'F-{counter["n"]:03d}', name=name,
            base_price=Decimal(price), current_price=Decimal(price),
            stock=stock, category=cat or category,
        )
    return _make


@pytest.fixture
def customer_user(db):
    user = User.objects.create_user(
        'buyer', 'buyer@test.by', PASSWORD, first_name='Иван', last_name='Петров')
    Customer.objects.create(
        user=user, phone='+375 (29) 123-45-67',
        address='Минск, ул. Тестовая 1', birth_date=date(1990, 1, 1))
    return user


@pytest.fixture
def other_customer_user(db):
    user = User.objects.create_user('other', 'o@test.by', PASSWORD)
    Customer.objects.create(
        user=user, phone='+375 (33) 765-43-21',
        address='Минск', birth_date=date(1985, 5, 5))
    return user


@pytest.fixture
def employee_user(db):
    user = User.objects.create_user('staff', 's@test.by', PASSWORD)
    Employee.objects.create(
        user=user, position='Продавец', phone='+375 (44) 111-22-33',
        email='s@test.by', birth_date=date(1992, 2, 2),
        hire_date=date(2020, 1, 1))
    return user


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser('root', 'root@test.by', PASSWORD)


@pytest.fixture
def pickup_point(db):
    return PickupPoint.objects.create(
        name='Центр', address='Минск, пр. Независимости 1',
        working_hours='9-21', phone='+375 (29) 000-00-00')


@pytest.fixture
def promo(db):
    today = timezone.now().date()
    return PromoCode.objects.create(
        code='SALE10', discount_percent=10,
        valid_from=today - timedelta(days=1), valid_to=today + timedelta(days=30),
        max_usage=5)


@pytest.fixture
def login(db):
    """login(user) -> авторизованный Client."""
    def _login(user):
        client = Client()
        assert client.login(username=user.username, password=PASSWORD)
        return client
    return _login


@pytest.fixture
def buyer_client(login, customer_user):
    return login(customer_user)

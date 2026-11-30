"""UI-автотесты (ЛР4, п. 4): Playwright + pytest-django.

- Сайт поднимается фикстурой live_server на чистой тестовой БД.
- Каждый тест создаёт свои данные фабриками ниже и не зависит от других тестов.
- Ожидания только явные: expect(...) из Playwright, без time.sleep.
- При падении теста (в том числе ожидаемом xfail) сохраняется скриншот в ui_tests/artifacts/.

Запуск:  python -m pytest ui_tests                  (Chromium)
         python -m pytest ui_tests --browser-channel chrome
         python -m pytest ui_tests --browser-channel msedge
"""
import os
import re
from datetime import date, timedelta
from decimal import Decimal
from itertools import count
from pathlib import Path

import pytest

# ORM вызывается из теста, пока Playwright держит свой цикл событий
os.environ.setdefault('DJANGO_ALLOW_ASYNC_UNSAFE', 'true')

ARTIFACTS = Path(__file__).parent / 'artifacts'
PASSWORD = 'Ui-Pass-2026!'
_seq = count(1)


@pytest.fixture
def app_url(live_server):
    return live_server.url


@pytest.fixture
def category(transactional_db):
    from shop.models import Category
    return Category.objects.create(name='Корма')


@pytest.fixture
def make_product(category):
    from shop.models import Product

    def _make(name='Корм для кошек', price='5.00', stock=10):
        n = next(_seq)
        return Product.objects.create(article=f'UI-{n:03d}', name=name, base_price=Decimal(price),
                                      current_price=Decimal(price), stock=stock,
                                      category=category)
    return _make


@pytest.fixture
def make_customer(transactional_db):
    from django.contrib.auth.models import User
    from shop.models import Customer

    def _make(username=None):
        username = username or f'ui_buyer_{next(_seq)}'
        user = User.objects.create_user(username, f'{username}@ui.by', PASSWORD)
        Customer.objects.create(user=user, phone='+375 (29) 123-45-67', address='Минск',
                                birth_date=date(1995, 1, 1))
        return user
    return _make


@pytest.fixture
def make_promo(transactional_db):
    from django.utils import timezone
    from shop.models import PromoCode

    def _make(code, percent=10):
        today = timezone.now().date()
        return PromoCode.objects.create(code=code, discount_percent=percent, max_usage=100,
                                        valid_from=today - timedelta(days=1),
                                        valid_to=today + timedelta(days=10))
    return _make


@pytest.fixture
def pickup_point(transactional_db):
    from shop.models import PickupPoint
    return PickupPoint.objects.create(name='Центр', address='Минск', working_hours='9-21',
                                      phone='+375 (29) 000-00-00')


@pytest.fixture
def logged_in(page, app_url):
    """logged_in(user) — входит через форму и возвращает page."""
    from ui_tests.pages import LoginPage

    def _login(user):
        login = LoginPage(page, app_url).open()
        login.login(user.username, PASSWORD)
        page.wait_for_url(re.compile(r'.*/dashboard/$'))
        return page
    return _login


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Скриншот страницы, если тест упал (или ожидаемо упал — xfail)."""
    outcome = yield
    report = outcome.get_result()
    failed = report.failed or (report.skipped and hasattr(report, 'wasxfail'))
    if report.when == 'call' and failed:
        page = item.funcargs.get('page')
        if page is not None:
            ARTIFACTS.mkdir(exist_ok=True)
            name = re.sub(r'[^\w.-]', '_', item.name)
            path = ARTIFACTS / f'{name}.png'
            page.screenshot(path=str(path), full_page=True)
            report.sections.append(('screenshot', str(path)))

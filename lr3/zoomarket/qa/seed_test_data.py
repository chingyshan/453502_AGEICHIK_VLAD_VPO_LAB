"""Тестовые данные для ручных тест-кейсов (ЛР3) и UI-проверок (ЛР4).

Запуск только на КОПИИ базы:
    set ZOOMARKET_DB=qa\\tmp\\qa.sqlite3
    python qa\\seed_test_data.py

Скрипт идемпотентен: повторный запуск пересоздаёт QA-объекты с исходными значениями.
"""
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'zoomarket.settings')

if not os.environ.get('ZOOMARKET_DB'):
    sys.exit('Укажите ZOOMARKET_DB — скрипт нельзя запускать на основной базе.')

import django  # noqa: E402

django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.utils import timezone  # noqa: E402

from shop.models import (  # noqa: E402
    Category, Customer, Employee, Order, PickupPoint, Product, PromoCode, Review,
)

PASSWORD = 'QaPass-2026!'


def user(username, **profile):
    User.objects.filter(username=username).delete()
    if profile.get('superuser'):
        return User.objects.create_superuser(username, f'{username}@qa.by', PASSWORD)
    u = User.objects.create_user(username, f'{username}@qa.by', PASSWORD,
                                 first_name=profile.get('first', 'QA'),
                                 last_name=profile.get('last', username))
    if profile.get('customer'):
        Customer.objects.create(user=u, phone='+375 (29) 111-22-33', address='Минск',
                                birth_date=date(1995, 1, 1),
                                is_regular=profile.get('regular', False))
    if profile.get('employee'):
        Employee.objects.create(user=u, position='Продавец', phone='+375 (44) 111-22-33',
                                email=f'{username}@qa.by', birth_date=date(1990, 1, 1),
                                hire_date=date(2022, 1, 1))
    return u


def main():
    feed, _ = Category.objects.get_or_create(name='Корма')
    cages, _ = Category.objects.get_or_create(name='Клетки и переноски')

    user('qa_buyer', customer=True, first='Анна', last='Тестова')
    user('qa_buyer2', customer=True, first='Борис', last='Проверкин')
    user('qa_regular', customer=True, regular=True, first='Вера', last='Постоянная')
    user('qa_staff', employee=True, first='Глеб', last='Сотрудников')
    user('qa_admin', superuser=True)

    Product.objects.filter(article__startswith='QA-').delete()
    products = [
        ('QA-001', 'QA Корм тестовый', '5.00', 10, feed),
        ('QA-002', 'QA Лежак тестовый', '55.00', 5, cages),
        ('QA-003', 'QA Нет в наличии', '7.00', 0, feed),
        ('QA-004', 'QA Последний экземпляр', '12.00', 1, feed),
    ]
    for article, name, price, stock, cat in products:
        Product.objects.create(article=article, name=name, base_price=Decimal(price),
                               current_price=Decimal(price), stock=stock, category=cat,
                               description=f'Тестовый товар {article}')

    PickupPoint.objects.get_or_create(name='QA Точка', defaults={
        'address': 'Минск, ул. Тестовая 1', 'working_hours': '9:00-21:00',
        'phone': '+375 (29) 000-00-00'})

    today = timezone.now().date()
    common = dict(valid_from=today - timedelta(days=1), valid_to=today + timedelta(days=30),
                  max_usage=1000)
    PromoCode.objects.filter(code__startswith='QA').delete()
    PromoCode.objects.create(code='QA10', discount_percent=10, **common)
    PromoCode.objects.create(code='QAMIN100', discount_percent=10,
                             min_order_amount=Decimal('100'), **common)
    PromoCode.objects.create(code='QACAP5', discount_percent=50,
                             max_discount=Decimal('5'), **common)
    PromoCode.objects.create(code='QAVIP', discount_percent=20,
                             for_regular_customers_only=True, **common)
    dog = PromoCode.objects.create(code='QADOG', discount_percent=10, **common)
    dog.categories.add(feed)
    PromoCode.objects.create(code='QAOLD', discount_percent=50,
                             valid_from=today - timedelta(days=60),
                             valid_to=today - timedelta(days=30))

    Order.objects.filter(user__username__startswith='qa_').delete()
    Review.objects.filter(author__username__startswith='qa_').delete()
    print('QA-данные созданы')


if __name__ == '__main__':
    main()

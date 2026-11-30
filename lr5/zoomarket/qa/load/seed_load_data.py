"""Данные для нагрузочного теста (ЛР5): 300 покупателей и товары с большим остатком.

Запуск только на копии базы (переменная ZOOMARKET_DB обязательна).
Каждый виртуальный пользователь Locust получает свою учётную запись load_buyer_NNN,
чтобы корзины не пересекались; остатки большие, чтобы заказы не упирались в склад.
"""
import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'zoomarket.settings')
if not os.environ.get('ZOOMARKET_DB'):
    sys.exit('Укажите ZOOMARKET_DB — скрипт нельзя запускать на основной базе.')

import django  # noqa: E402

django.setup()

from django.contrib.auth.hashers import make_password  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402

from shop.models import Category, Customer, Product  # noqa: E402

PASSWORD = 'LoadPass-2026!'
BUYERS = 300


def main():
    User.objects.filter(username__startswith='load_').delete()
    hashed = make_password(PASSWORD)
    users = User.objects.bulk_create([
        User(username=f'load_buyer_{i:03d}', password=hashed, email=f'b{i}@load.by')
        for i in range(1, BUYERS + 1)])
    Customer.objects.bulk_create([
        Customer(user=u, phone='+375 (29) 123-45-67', address='Минск', birth_date=date(1990, 1, 1))
        for u in users])
    User.objects.create_superuser('load_admin', 'admin@load.by', PASSWORD)

    feed, _ = Category.objects.get_or_create(name='Корма')
    Product.objects.filter(article__startswith='LOAD-').delete()
    Product.objects.bulk_create([
        Product(article=f'LOAD-{i:02d}', name=f'Нагрузочный корм {i}', base_price=Decimal('5.00'),
                current_price=Decimal(5 + i), stock=1_000_000, category=feed)
        for i in range(1, 11)])
    print(f'Создано покупателей: {BUYERS}, товаров: 10')


if __name__ == '__main__':
    main()

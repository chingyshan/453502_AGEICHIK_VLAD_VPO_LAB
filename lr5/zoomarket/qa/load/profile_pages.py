"""Профилирование страниц (ЛР5, п. 3): число SQL-запросов и время ответа каждой страницы.

Выполняется на копии базы из нагрузочного теста (qa/tmp/load.sqlite3), тестовым клиентом
Django, по 20 повторов. Результат: docs/lr5/results/page_profile.md.
"""
import os
import statistics
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))
os.environ.setdefault('ZOOMARKET_DB', str(BASE / 'qa' / 'tmp' / 'load.sqlite3'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'zoomarket.settings')
os.environ['DEBUG'] = 'false'
os.environ['ALLOWED_HOSTS'] = 'testserver'

import django  # noqa: E402

django.setup()

from django.contrib.auth.hashers import check_password  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from shop.models import Cart, CartItem, Product  # noqa: E402

REPEATS = 20


def measure(client, path):
    times, queries = [], 0
    for _ in range(REPEATS):
        with CaptureQueriesContext(connection) as ctx:
            start = time.perf_counter()
            client.get(path)
            times.append((time.perf_counter() - start) * 1000)
        queries = len(ctx.captured_queries)
    return statistics.median(times), queries


def main():
    guest = Client()
    buyer = Client()
    user = User.objects.get(username='load_buyer_001')
    buyer.force_login(user)
    cart, _ = Cart.objects.get_or_create(user=user)
    cart.items.all().delete()
    for p in Product.objects.filter(article__startswith='LOAD-')[:5]:
        CartItem.objects.create(cart=cart, product=p, quantity=1)
    admin = Client()
    admin.force_login(User.objects.get(username='load_admin'))
    pid = Product.objects.filter(article__startswith='LOAD-').first().id
    rows = []
    for title, client, path in [
            ('Главная /', guest, '/'), ('Каталог /catalog/', guest, '/catalog/'),
            ('Каталог: поиск', guest, '/catalog/?search=корм&sort=price_asc'),
            ('Карточка товара', guest, f'/product/{pid}/'),
            ('Корзина (5 позиций)', buyer, '/cart/'),
            ('Оформление: форма (5 позиций)', buyer, '/checkout/'),
            ('Статистика', admin, '/statistics/')]:
        ms, q = measure(client, path)
        rows.append((title, q, ms))
    start = time.perf_counter()
    for _ in range(5):
        check_password('LoadPass-2026!', user.password)
    hash_ms = (time.perf_counter() - start) * 1000 / 5
    lines = ['| Страница | SQL-запросов | Медиана времени, мс |', '|---|---|---|']
    lines += [f'| {t} | {q} | {ms:.1f} |' for t, q, ms in rows]
    lines += ['', f'Проверка пароля (PBKDF2, {user.password.split("$")[1]} итераций): '
              f'**{hash_ms:.0f} мс** на один вход.']
    out = BASE / 'docs' / 'lr5' / 'results' / 'page_profile.md'
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()

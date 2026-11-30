"""Профиль нагрузки ZOOMARKET (ЛР5) для Locust.

Типы пользователей (веса = доля в общей массе):
- Visitor  (7) — гость смотрит главную, каталог, поиск, фильтр, карточку; пауза 1–3 с;
- Buyer    (2) — покупатель: вход, каталог, корзина, оформление заказа; пауза 2–5 с;
- Manager  (1) — сотрудник/администратор открывает статистику; пауза 5–10 с.

Профиль выбирается переменной LOAD_PROFILE:
- baseline — 1 пользователь (эталонное время отклика);
- load     — 50 пользователей (ожидаемая нагрузка);
- stress   — ступени 25 → 50 → 100 → 150 → 200 → 300 → 400, затем снятие нагрузки до 10
             (проверка восстановления).
"""
import itertools
import os
import random
import re

from locust import HttpUser, LoadTestShape, SequentialTaskSet, between, task

PASSWORD = 'LoadPass-2026!'
PRODUCT_IDS = [int(x) for x in os.environ.get('LOAD_PRODUCT_IDS', '1').split(',')]
_buyer_numbers = itertools.cycle(range(1, 301))
SEARCHES = ['корм', 'Корм', 'Нагрузочный', 'LOAD-0', 'игрушка']


class Visitor(HttpUser):
    weight = 7
    wait_time = between(1, 3)

    @task(2)
    def home(self):
        self.client.get('/', name='Главная /')

    @task(4)
    def catalog(self):
        self.client.get('/catalog/', name='Каталог /catalog/')

    @task(2)
    def search(self):
        self.client.get(f'/catalog/?search={random.choice(SEARCHES)}&sort=price_asc',
                        name='Каталог: поиск и сортировка')

    @task(1)
    def price_filter(self):
        self.client.get('/catalog/?min_price=5&max_price=12', name='Каталог: фильтр цены')

    @task(3)
    def product(self):
        self.client.get(f'/product/{random.choice(PRODUCT_IDS)}/', name='Карточка /product/[id]/')


class Buyer(HttpUser):
    weight = 2
    wait_time = between(2, 5)

    def on_start(self):
        self.username = f'load_buyer_{next(_buyer_numbers):03d}'
        self.client.get('/accounts/login/', name='Вход: форма')
        self.client.post('/accounts/login/', name='Вход: POST', data={
            'username': self.username, 'password': PASSWORD,
            'csrfmiddlewaretoken': self.client.cookies.get('csrftoken', '')},
            headers={'Referer': self.client.base_url + '/accounts/login/'})

    @task(3)
    def browse_and_add(self):
        self.client.get('/catalog/', name='Каталог /catalog/')
        self.client.get(f'/cart/add/{random.choice(PRODUCT_IDS)}/', name='Корзина: добавить',
                        allow_redirects=False)
        self.client.get('/cart/', name='Корзина /cart/')

    @task(1)
    def checkout(self):
        self.client.get(f'/cart/add/{random.choice(PRODUCT_IDS)}/', name='Корзина: добавить',
                        allow_redirects=False)
        page = self.client.get('/checkout/', name='Оформление: форма')
        if page.status_code != 200:
            return
        with self.client.post('/checkout/', name='Оформление: POST', allow_redirects=False,
                              catch_response=True, data={
                                  'customer_name': 'Нагрузка', 'customer_phone':
                                  '+375 (29) 123-45-67',
                                  'csrfmiddlewaretoken': self.client.cookies.get('csrftoken', '')},
                              headers={'Referer': self.client.base_url + '/checkout/'}) as resp:
            if resp.status_code == 302 and re.search(r'/order/\d+/confirmation/',
                                                     resp.headers.get('Location', '')):
                resp.success()
            else:
                resp.failure(f'заказ не создан: HTTP {resp.status_code}')


class Manager(HttpUser):
    weight = 1
    wait_time = between(5, 10)

    def on_start(self):
        self.client.get('/accounts/login/', name='Вход: форма')
        self.client.post('/accounts/login/', name='Вход: POST', data={
            'username': 'load_admin', 'password': PASSWORD,
            'csrfmiddlewaretoken': self.client.cookies.get('csrftoken', '')},
            headers={'Referer': self.client.base_url + '/accounts/login/'})

    @task
    def statistics(self):
        self.client.get('/statistics/', name='Статистика /statistics/')


def login(client, host, username):
    client.get('/accounts/login/', name='Вход: форма')
    client.post('/accounts/login/', name='Вход: POST', data={
        'username': username, 'password': PASSWORD,
        'csrfmiddlewaretoken': client.cookies.get('csrftoken', '')},
        headers={'Referer': host + '/accounts/login/'})


def logout(client, host):
    client.post('/accounts/logout/', name='Выход: POST', allow_redirects=False, data={
        'csrfmiddlewaretoken': client.cookies.get('csrftoken', '')},
        headers={'Referer': host + '/'})


class FullScenario(SequentialTaskSet):
    """Все ключевые операции по очереди — для эталонного времени отклика."""

    @task
    def guest_pages(self):
        Visitor.home(self)
        Visitor.catalog(self)
        Visitor.search(self)
        Visitor.price_filter(self)
        Visitor.product(self)

    @task
    def buyer_flow(self):
        login(self.client, self.user.host, 'load_buyer_300')
        Buyer.browse_and_add(self)
        Buyer.checkout(self)
        logout(self.client, self.user.host)

    @task
    def manager_flow(self):
        login(self.client, self.user.host, 'load_admin')
        Manager.statistics(self)
        logout(self.client, self.user.host)


class BaselineUser(HttpUser):
    """Только для профиля baseline (locust ... BaselineUser); в других профилях вес 0."""
    weight = 1 if os.environ.get('LOAD_PROFILE') == 'baseline' else 0
    wait_time = between(1, 2)
    tasks = [FullScenario]


PROFILE = os.environ.get('LOAD_PROFILE', 'load')
STAGE_SECONDS = int(os.environ.get('STAGE_SECONDS', '60'))

if PROFILE == 'stress':
    class StressShape(LoadTestShape):
        """Ступенчатый рост до отказа и снятие нагрузки (восстановление)."""
        stages = [25, 50, 100, 150, 200, 300, 400, 10]

        def tick(self):
            t = self.get_run_time()
            index = int(t // STAGE_SECONDS)
            if index >= len(self.stages):
                return None
            users = self.stages[index]
            return users, max(10, users // 5)

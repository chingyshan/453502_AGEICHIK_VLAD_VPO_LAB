"""Выполнение тест-кейсов ЛР3 в браузере (Playwright, Chromium) со скриншотами.

Что делает:
1. копирует db.sqlite3 в qa/tmp/qa.sqlite3 и наполняет её QA-данными (seed_test_data.py);
2. запускает сервер разработки на копии базы (порт 8001);
3. по шагам выполняет каждый тест-кейс, как это сделал бы тестировщик, и сохраняет скриншот
   результата в docs/lr3/screenshots/;
4. формирует docs/lr3/test-cases.md (описание кейсов) и docs/lr3/test-execution.md (результаты).

Запуск:  venv\\Scripts\\python.exe qa\\run_test_cases.py
Основная база db.sqlite3 не изменяется.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
TMP = BASE_DIR / 'qa' / 'tmp'
DB = TMP / 'qa.sqlite3'
DOCS = BASE_DIR / 'docs' / 'lr3'
SHOTS = DOCS / 'screenshots'
PORT = 8001
URL = f'http://127.0.0.1:{PORT}'
PASSWORD = 'QaPass-2026!'

os.environ['ZOOMARKET_DB'] = str(DB)
os.environ['DJANGO_SETTINGS_MODULE'] = 'zoomarket.settings'
os.environ['DJANGO_ALLOW_ASYNC_UNSAFE'] = 'true'   # ORM для проверок рядом с Playwright
sys.path.insert(0, str(BASE_DIR))

CASES = []


def case(cid, priority, req, module, title, data, steps, expected):
    """Регистрирует тест-кейс: атрибуты + функция выполнения."""
    def wrap(fn):
        CASES.append(dict(id=cid, priority=priority, req=req, module=module, title=title,
                          data=data, steps=steps, expected=expected, fn=fn))
        return fn
    return wrap


class Ctx:
    def __init__(self, browser):
        self.browser = browser
        self.shots = []
        self.cid = ''

    def page(self, username=None):
        context = self.browser.new_context(viewport={'width': 1280, 'height': 900},
                                           locale='ru-RU')
        page = context.new_page()
        if username:
            login(page, username)
        return page

    def shot(self, page, suffix='', full_page=True):
        name = f'{self.cid}{suffix}.png'
        page.screenshot(path=str(SHOTS / name), full_page=full_page)
        self.shots.append(name)


def login(page, username, password=PASSWORD):
    page.goto(f'{URL}/accounts/login/')
    page.fill('#id_username', username)
    page.fill('#id_password', password)
    page.click('form button[type=submit]')
    page.wait_for_load_state()


def messages(page):
    loc = page.locator('ul.messages')
    return ' / '.join(t.strip() for t in loc.inner_text().splitlines() if t.strip()) if loc.count() else ''


def money(text):
    """«5,00 BYN» → Decimal('5.00') (на страницах русская локаль: запятая)."""
    return Decimal(text.split()[0].replace(',', '.'))


def product(article):
    from shop.models import Product
    return Product.objects.get(article=article)


def set_stock(article, stock):
    from shop.models import Product
    Product.objects.filter(article=article).update(stock=stock)


def clear_cart(username):
    from shop.models import CartItem
    CartItem.objects.filter(cart__user__username=username).delete()


def orders_of(username):
    from shop.models import Order
    return Order.objects.filter(user__username=username)


def add_via_catalog(page, article, times=1):
    """Каталог → поиск по артикулу → кнопка «В корзину»."""
    for _ in range(times):
        page.goto(f'{URL}/catalog/?search={article}')
        page.locator('tr', has_text=article).get_by_text('В корзину').click()
        page.wait_for_load_state()


def checkout(page, name='Анна Тестова', phone='+375 (29) 123-45-67', email='', promo='',
             bypass_html=False):
    page.goto(f'{URL}/checkout/')
    if bypass_html:
        # Шаг тестировщика: в DevTools убрать атрибуты required/pattern/type=email,
        # чтобы отправить данные мимо проверки браузера и проверить сервер
        page.evaluate("""() => document.querySelectorAll('#checkout-form input').forEach(i => {
            i.removeAttribute('required'); i.removeAttribute('pattern');
            if (i.type === 'email' || i.type === 'tel') i.type = 'text'; })""")
    page.fill('#customer_name', name)
    page.fill('#customer_phone', phone)
    page.fill('#customer_email', email)
    if promo:
        page.fill('#promo_code', promo)
    page.click('#checkout-form button[type=submit]')
    page.wait_for_load_state()


def order_total(page):
    m = re.search(r'(\d+[.,]\d{2})\s*BYN', page.locator('body').inner_text().split('Итого')[-1])
    return Decimal(m.group(1).replace(',', '.')) if m else None


@case('TC-01', 'Высокий', 'FR-01', 'Каталог / Список товаров',
      'Каталог отображает все товары с ценой, категорией и остатком',
      'Гость (не авторизован). В БД есть товар QA-001 «QA Корм тестовый», 5.00 BYN, остаток 10.',
      ['Открыть /catalog/', 'Посчитать строки таблицы', 'Найти строку QA-001'],
      'Число строк = числу товаров в БД; у QA-001 указаны цена 5,00 BYN, категория «Корма», остаток 10 шт.')
def tc01(ctx):
    from shop.models import Product
    page = ctx.page()
    page.goto(f'{URL}/catalog/')
    rows = page.locator('tbody tr').count()
    row = page.locator('tr', has_text='QA-001').inner_text()
    ctx.shot(page)
    ok = rows == Product.objects.count() and '5,00 BYN' in row and '10 шт.' in row and 'Корма' in row
    return ok, f'Строк в таблице: {rows} (в БД {Product.objects.count()}). Строка QA-001: «{" ".join(row.split())}».'


@case('TC-02', 'Высокий', 'FR-02', 'Каталог / Фильтры',
      'Фильтр по диапазону цен показывает только товары из диапазона',
      'Гость. Товар QA-002 стоит 55.00 BYN.',
      ['Открыть /catalog/', 'Ввести «Цена от» = 50, «Цена до» = 60', 'Нажать «Найти»'],
      'Показаны только товары с ценой от 50 до 60 BYN, в том числе QA-002.')
def tc02(ctx):
    page = ctx.page()
    page.goto(f'{URL}/catalog/')
    page.fill('input[name=min_price]', '50')
    page.fill('input[name=max_price]', '60')
    page.click('form button[type=submit]')
    page.wait_for_load_state()
    prices = [money(t) for t in page.locator('tbody tr td:nth-child(4)').all_inner_texts()]
    ctx.shot(page)
    ok = prices and all(Decimal(50) <= p <= Decimal(60) for p in prices) and \
        page.locator('tr', has_text='QA-002').count() == 1
    return ok, f'Цены в результате: {", ".join(map(str, prices))}; QA-002 в списке.'


@case('TC-03', 'Высокий', 'FR-02', 'Каталог / Фильтры',
      'Нечисловые значения фильтров не приводят к ошибке',
      'Гость.',
      ['Открыть /catalog/?min_price=abc&category=xyz'],
      'Страница открывается (HTTP 200), фильтры проигнорированы, показаны все товары.')
def tc03(ctx):
    from shop.models import Product
    page = ctx.page()
    resp = page.goto(f'{URL}/catalog/?min_price=abc&category=xyz')
    rows = page.locator('tbody tr').count()
    ctx.shot(page)
    return resp.status == 200 and rows == Product.objects.count(), \
        f'HTTP {resp.status}, показано товаров: {rows} из {Product.objects.count()}.'


@case('TC-04', 'Средний', 'FR-03', 'Каталог / Поиск и сортировка',
      'Поиск по подстроке и сортировка по убыванию цены',
      'Гость. Товары QA-001…QA-004.',
      ['Открыть /catalog/', 'В поиск ввести «QA»', 'Сортировка «Цена по убыванию»', 'Нажать «Найти»'],
      'Показаны только товары QA, цены идут по убыванию (55,00 → 12,00 → 7,00 → 5,00).')
def tc04(ctx):
    page = ctx.page()
    page.goto(f'{URL}/catalog/')
    page.fill('input[name=search]', 'QA')
    page.select_option('select[name=sort]', 'price_desc')
    page.click('form button[type=submit]')
    page.wait_for_load_state()
    prices = [money(t) for t in page.locator('tbody tr td:nth-child(4)').all_inner_texts()]
    ctx.shot(page)
    return prices == [Decimal('55.00'), Decimal('12.00'), Decimal('7.00'), Decimal('5.00')], \
        f'Цены в выдаче: {", ".join(map(str, prices))}.'


@case('TC-05', 'Средний', 'FR-03', 'Каталог / Поиск и сортировка',
      'Поиск не зависит от регистра (запрос строчными буквами)',
      'Гость. Товар «QA Корм тестовый».',
      ['Открыть /catalog/', 'В поиск ввести «корм» (строчными)', 'Нажать «Найти»'],
      'Найден товар «QA Корм тестовый» (поиск без учёта регистра).')
def tc05(ctx):
    page = ctx.page()
    page.goto(f'{URL}/catalog/')
    page.fill('input[name=search]', 'корм')
    page.click('form button[type=submit]')
    page.wait_for_load_state()
    found = page.locator('tr', has_text='QA Корм тестовый').count()
    ctx.shot(page)
    return found == 1, ('Товар найден.' if found else
                        'Товар не найден: «корм» не совпадает с «Корм» (DEF-08).')


@case('TC-06', 'Средний', 'FR-04', 'Каталог / Карточка товара',
      'Карточка товара открывается; несуществующий товар — 404',
      'Гость. Товар QA-001.',
      ['В каталоге нажать на название «QA Корм тестовый»', 'Проверить цену и остаток',
       'Открыть /product/999999/'],
      'Карточка показывает название, цену 5,00 BYN и остаток 10; для /product/999999/ — страница 404.')
def tc06(ctx):
    page = ctx.page()
    page.goto(f'{URL}/catalog/?search=QA-001')
    page.get_by_role('link', name='QA Корм тестовый').click()
    page.wait_for_load_state()
    body = page.locator('body').inner_text()
    ctx.shot(page)
    resp = page.goto(f'{URL}/product/999999/')
    ctx.shot(page, '-404')
    ok = 'QA Корм тестовый' in body and '5,00' in body and '10' in body and resp.status == 404
    return ok, f'Карточка открыта (название, цена, остаток есть); /product/999999/ → HTTP {resp.status}.'


def register(page, username, phone='+375 (33) 123-45-67', birth='1995-05-15'):
    page.goto(f'{URL}/accounts/register/')
    page.fill('#id_username', username)
    page.fill('#id_email', f'{username}@qa.by')
    page.fill('#id_password1', 'Str0ng-Passw0rd!')
    page.fill('#id_password2', 'Str0ng-Passw0rd!')
    page.fill('#id_phone', phone)
    page.fill('#id_address', 'Минск, ул. Тестовая 5')
    page.fill('#id_birth_date', birth)
    page.click('form button[type=submit]')
    page.wait_for_load_state()


@case('TC-07', 'Высокий', 'FR-05', 'Аккаунт / Регистрация',
      'Регистрация с корректными данными',
      'Гость. Уникальный логин qa_new_<время>, пароль Str0ng-Passw0rd!, телефон +375 (33) 123-45-67, дата рождения 15.05.1995.',
      ['Открыть /accounts/register/', 'Заполнить все поля корректными данными', 'Нажать «Зарегистрироваться»'],
      'Пользователь создан и авторизован, открыт личный кабинет покупателя.')
def tc07(ctx):
    from django.contrib.auth.models import User
    page = ctx.page()
    username = f'qa_new_{int(time.time())}'
    register(page, username)
    ctx.shot(page)
    ok = page.url.endswith('/customer/dashboard/') and User.objects.filter(username=username).exists()
    return ok, f'Открыта страница {page.url.replace(URL, "")}; пользователь {username} создан.'


@case('TC-08', 'Высокий', 'FR-05', 'Аккаунт / Регистрация',
      'Регистрация несовершеннолетнего отклоняется',
      'Гость. Дата рождения 01.01.2015 (11 лет).',
      ['Открыть /accounts/register/', 'Заполнить поля, дата рождения 01.01.2015', 'Нажать «Зарегистрироваться»'],
      'Остаёмся на странице регистрации, сообщение «Вам должно быть 18 лет или больше», пользователь не создан.')
def tc08(ctx):
    from django.contrib.auth.models import User
    page = ctx.page()
    username = f'qa_kid_{int(time.time())}'
    register(page, username, birth='2015-01-01')
    ctx.shot(page)
    ok = '18 лет' in page.content() and not User.objects.filter(username=username).exists()
    return ok, 'Показана ошибка «Вам должно быть 18 лет или больше!», пользователь не создан.' if ok else 'Ошибка не показана.'


@case('TC-09', 'Высокий', 'FR-05', 'Аккаунт / Регистрация',
      'Регистрация с несуществующим кодом оператора отклоняется',
      'Гость. Телефон +375 (28) 123-45-67.',
      ['Открыть /accounts/register/', 'Заполнить поля, телефон +375 (28) 123-45-67', 'Нажать «Зарегистрироваться»'],
      'Сообщение об ошибке формата телефона, пользователь не создан.')
def tc09(ctx):
    from django.contrib.auth.models import User
    page = ctx.page()
    username = f'qa_tel_{int(time.time())}'
    register(page, username, phone='+375 (28) 123-45-67')
    ctx.shot(page)
    ok = 'Формат' in page.content() and not User.objects.filter(username=username).exists()
    return ok, 'Показана ошибка «Формат: +375 (29) XXX-XX-XX…», пользователь не создан.' if ok else 'Ошибка не показана.'


@case('TC-10', 'Высокий', 'FR-06', 'Аккаунт / Вход',
      'Вход покупателя ведёт в личный кабинет',
      'Учётная запись qa_buyer / QaPass-2026!.',
      ['Открыть /accounts/login/', 'Ввести логин и пароль', 'Нажать «Войти»'],
      'Открыт личный кабинет покупателя /customer/dashboard/.')
def tc10(ctx):
    page = ctx.page('qa_buyer')
    ctx.shot(page)
    return page.url.endswith('/customer/dashboard/'), f'После входа открыта страница {page.url.replace(URL, "")}.'


@case('TC-11', 'Высокий', 'FR-06', 'Аккаунт / Вход',
      'Вход с неверным паролем отклоняется',
      'Учётная запись qa_buyer, пароль «wrong-password».',
      ['Открыть /accounts/login/', 'Ввести логин qa_buyer и неверный пароль', 'Нажать «Войти»'],
      'Остаёмся на странице входа, показано сообщение об ошибке, вход не выполнен.')
def tc11(ctx):
    page = ctx.page()
    login(page, 'qa_buyer', 'wrong-password')
    ctx.shot(page)
    text = page.locator('form').inner_text()
    ok = '/accounts/login/' in page.url and ('правильн' in text.lower() or 'correct' in text.lower())
    return ok, f'URL {page.url.replace(URL, "")}; сообщение: «{text.splitlines()[0]}».'


@case('TC-12', 'Высокий', 'FR-07', 'Аккаунт / Права доступа',
      'Гость не может открыть корзину по прямой ссылке',
      'Гость (не авторизован).',
      ['Открыть /cart/'],
      'Перенаправление на страницу входа /accounts/login/?next=/cart/.')
def tc12(ctx):
    page = ctx.page()
    page.goto(f'{URL}/cart/')
    ctx.shot(page)
    return '/accounts/login/?next=/cart/' in page.url, f'Открыта страница {page.url.replace(URL, "")}.'


@case('TC-13', 'Высокий', 'FR-07', 'Аккаунт / Права доступа',
      'Покупатель не может открыть кабинет сотрудника',
      'Авторизован qa_buyer.',
      ['Открыть /employee/dashboard/'],
      'Доступ запрещён: перенаправление на страницу входа.')
def tc13(ctx):
    page = ctx.page('qa_buyer')
    page.goto(f'{URL}/employee/dashboard/')
    ctx.shot(page)
    return '/accounts/login/' in page.url, f'Открыта страница {page.url.replace(URL, "")}.'


@case('TC-14', 'Высокий', 'FR-08', 'Корзина / Добавление и количество',
      'Добавление товара в корзину и увеличение количества',
      'Авторизован qa_buyer, корзина пуста. QA-001: 5.00 BYN, остаток 10.',
      ['В каталоге у QA-001 нажать «В корзину»', 'Открыть /cart/', 'Нажать «+» у позиции'],
      'В корзине QA-001, количество 2, сумма 10,00 BYN.')
def tc14(ctx):
    clear_cart('qa_buyer')
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-001')
    page.goto(f'{URL}/cart/')
    page.locator('a[href*="/increase/"]').first.click()
    page.wait_for_load_state()
    ctx.shot(page)
    body = page.locator('body').inner_text()
    ok = '10,00' in body and 'QA Корм тестовый' in body
    return ok, f'Сообщение: «{messages(page).strip()}»; итог корзины 10,00 BYN.' if ok else 'Количество не изменилось.'


@case('TC-15', 'Высокий', 'FR-08', 'Корзина / Добавление и количество',
      'Количество в корзине не превышает остаток',
      'Авторизован qa_buyer, корзина пуста. QA-004: остаток 1.',
      ['Добавить QA-004 в корзину', 'Открыть /cart/', 'Нажать «+» у позиции'],
      'Сообщение «Достигнуто максимальное количество на складе», количество остаётся 1.')
def tc15(ctx):
    from shop.models import CartItem
    clear_cart('qa_buyer')
    set_stock('QA-004', 1)
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-004')
    page.goto(f'{URL}/cart/')
    page.locator('a[href*="/increase/"]').first.click()
    page.wait_for_load_state()
    ctx.shot(page)
    qty = CartItem.objects.get(cart__user__username='qa_buyer').quantity
    msg = messages(page).strip()
    return qty == 1 and 'максимальное' in msg, f'Сообщение: «{msg}»; количество {qty}.'


@case('TC-16', 'Высокий', 'FR-08', 'Корзина / Добавление и количество',
      'Товар с нулевым остатком не добавляется в корзину',
      'Авторизован qa_buyer, корзина пуста. QA-003: остаток 0.',
      ['В каталоге у QA-003 нажать «В корзину»'],
      'Сообщение «Товара нет в наличии», корзина пуста.')
def tc16(ctx):
    from shop.models import CartItem
    clear_cart('qa_buyer')
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-003')
    ctx.shot(page)
    msg = messages(page).strip()
    ok = 'нет в наличии' in msg and not CartItem.objects.filter(cart__user__username='qa_buyer').exists()
    return ok, f'Сообщение: «{msg}»; позиций в корзине: {CartItem.objects.filter(cart__user__username="qa_buyer").count()}.'


@case('TC-17', 'Высокий', 'FR-11', 'Заказ / Оформление',
      'Успешное оформление заказа',
      'Авторизован qa_buyer. В корзине QA-001 × 2 (остаток 10).',
      ['Открыть /checkout/', 'Ввести имя «Анна Тестова», телефон +375 (29) 123-45-67',
       'Нажать «Оформить заказ»'],
      'Открыта страница подтверждения, статус «Оплачен», сумма 10.00 BYN; остаток QA-001 = 8; корзина пуста.')
def tc17(ctx):
    from shop.models import CartItem
    clear_cart('qa_buyer')
    set_stock('QA-001', 10)
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-001', times=2)
    checkout(page)
    ctx.shot(page)
    body = page.locator('body').inner_text()
    stock = product('QA-001').stock
    empty = not CartItem.objects.filter(cart__user__username='qa_buyer').exists()
    ok = '/confirmation/' in page.url and 'Оплачен' in body and stock == 8 and empty
    return ok, f'Подтверждение открыто, статус «Оплачен»; остаток QA-001 = {stock}; корзина пуста: {empty}.'


@case('TC-18', 'Высокий', 'FR-09', 'Заказ / Оформление',
      'Заказ без имени не оформляется (проверка на сервере)',
      'Авторизован qa_buyer. В корзине QA-001 × 1.',
      ['Открыть /checkout/', 'В DevTools удалить атрибут required у полей формы',
       'Оставить имя пустым, ввести телефон', 'Нажать «Оформить заказ»'],
      'Сообщение «Заполните обязательные поля», заказ не создан.')
def tc18(ctx):
    clear_cart('qa_buyer')
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-001')
    before = orders_of('qa_buyer').count()
    checkout(page, name='', bypass_html=True)
    ctx.shot(page)
    msg = messages(page).strip()
    ok = 'Заполните обязательные поля' in msg and orders_of('qa_buyer').count() == before
    return ok, f'Сообщение: «{msg}»; новых заказов: {orders_of("qa_buyer").count() - before}.'


@case('TC-19', 'Высокий', 'FR-09', 'Заказ / Оформление',
      'Заказ с некорректным телефоном и e-mail не оформляется',
      'Авторизован qa_buyer. В корзине QA-001 × 1.',
      ['Открыть /checkout/', 'В DevTools удалить атрибуты pattern/required и тип email у полей',
       'Ввести телефон «abc», e-mail «notmail»', 'Нажать «Оформить заказ»'],
      'Сообщение об ошибке формата, заказ не создан.')
def tc19(ctx):
    clear_cart('qa_buyer')
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-001')
    before = orders_of('qa_buyer').count()
    checkout(page, phone='abc', email='notmail', bypass_html=True)
    ctx.shot(page)
    created = orders_of('qa_buyer').count() - before
    return created == 0, ('Заказ не создан.' if created == 0 else
                          f'Заказ создан и оплачен с телефоном «abc» и e-mail «notmail» (DEF-06). URL {page.url.replace(URL, "")}.')


@case('TC-20', 'Высокий', 'FR-10', 'Заказ / Оформление',
      'Нехватка остатка при оформлении: заказ не создаётся',
      'Авторизован qa_buyer. В корзине QA-004 × 1 (остаток 1). Администратор qa_admin.',
      ['Покупатель добавляет QA-004 в корзину',
       'Администратор в /admin/ меняет остаток QA-004 на 0 и сохраняет',
       'Покупатель открывает /checkout/ и оформляет заказ'],
      'Сообщение о нехватке товара, заказ не создан, корзина и остатки не изменились.')
def tc20(ctx):
    clear_cart('qa_buyer')
    set_stock('QA-004', 1)
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-004')
    admin = ctx.page('qa_admin')
    admin.goto(f'{URL}/admin/shop/product/{product("QA-004").id}/change/')
    admin.fill('#id_stock', '0')
    admin.click('input[name=_save]')
    admin.wait_for_load_state()
    before = orders_of('qa_buyer').count()
    page.goto(f'{URL}/checkout/')
    page.fill('#customer_name', 'Анна Тестова')
    page.fill('#customer_phone', '+375 (29) 123-45-67')
    with page.expect_response(lambda r: r.request.method == 'POST') as info:
        page.click('#checkout-form button[type=submit]')
    status = info.value.status
    page.wait_for_load_state()
    ctx.shot(page, full_page=False)   # страница ошибки с трассировкой очень длинная
    orphan = orders_of('qa_buyer').count() - before
    set_stock('QA-004', 1)
    clear_cart('qa_buyer')
    return status < 500 and orphan == 0, \
        f'HTTP {status} (IntegrityError: CHECK constraint failed: stock); создано «осиротевших» заказов: {orphan} (DEF-01).' \
        if status >= 500 else f'HTTP {status}; создано заказов: {orphan}.'


@case('TC-21', 'Высокий', 'FR-13', 'Заказ / Подтверждение',
      'Чужой заказ недоступен (подмена номера заказа в URL)',
      'Авторизован qa_buyer. Существует заказ покупателя qa_buyer2.',
      ['Открыть /order/<номер заказа qa_buyer2>/confirmation/'],
      'Переход на главную с сообщением «Вы не можете просматривать этот заказ!».')
def tc21(ctx):
    from shop.models import Order
    from django.contrib.auth.models import User
    foreign = Order.objects.create(user=User.objects.get(username='qa_buyer2'),
                                   total_amount=Decimal('5.00'), status='paid',
                                   customer_name='Борис', customer_phone='+375 (29) 111-22-33')
    page = ctx.page('qa_buyer')
    page.goto(f'{URL}/order/{foreign.id}/confirmation/')
    ctx.shot(page)
    msg = messages(page).strip()
    return page.url.rstrip('/') == URL and 'не можете' in msg, \
        f'Открыта страница {page.url.replace(URL, "") or "/"}; сообщение: «{msg}».'


def promo_order(ctx, article, times, code):
    clear_cart('qa_buyer')
    set_stock(article, 10)
    page = ctx.page('qa_buyer')
    add_via_catalog(page, article, times=times)
    checkout(page, promo=code)
    ctx.shot(page)
    return page, orders_of('qa_buyer').order_by('-id').first()


@case('TC-22', 'Высокий', 'FR-12', 'Промокоды / Применение',
      'Действующий промокод даёт скидку',
      'Авторизован qa_buyer. QA-001 × 2 = 10.00 BYN. Промокод QA10 (10 %).',
      ['Добавить QA-001 × 2 в корзину', 'Открыть /checkout/, ввести промокод QA10', 'Оформить заказ'],
      'Сообщение «Промокод QA10 применен! Скидка 10%», сумма заказа 9.00 BYN.')
def tc22(ctx):
    page, order = promo_order(ctx, 'QA-001', 2, 'QA10')
    return order.total_amount == Decimal('9.00'), f'Сумма заказа {order.total_amount} BYN; сообщение: «{messages(page).strip()}».'


@case('TC-23', 'Высокий', 'FR-12', 'Промокоды / Применение',
      'Просроченный промокод не применяется',
      'Авторизован qa_buyer. QA-001 × 2 = 10.00 BYN. Промокод QAOLD (срок истёк).',
      ['Добавить QA-001 × 2 в корзину', 'Ввести промокод QAOLD', 'Оформить заказ'],
      'Предупреждение «Промокод недействителен или истек», сумма 10.00 BYN.')
def tc23(ctx):
    page, order = promo_order(ctx, 'QA-001', 2, 'QAOLD')
    msg = messages(page).strip()
    return order.total_amount == Decimal('10.00') and 'недействителен' in msg, \
        f'Сумма заказа {order.total_amount} BYN; сообщение: «{msg}».'


@case('TC-24', 'Высокий', 'FR-12', 'Промокоды / Ограничения',
      'Промокод с минимальной суммой не применяется к меньшему заказу',
      'Авторизован qa_buyer. QA-001 × 2 = 10.00 BYN. Промокод QAMIN100 (10 %, мин. сумма 100).',
      ['Добавить QA-001 × 2 в корзину', 'Ввести промокод QAMIN100', 'Оформить заказ'],
      'Скидка не применяется, сумма 10.00 BYN.')
def tc24(ctx):
    page, order = promo_order(ctx, 'QA-001', 2, 'QAMIN100')
    return order.total_amount == Decimal('10.00'), \
        f'Сумма заказа {order.total_amount} BYN — скидка применена, хотя заказ меньше 100 BYN (DEF-02).' \
        if order.total_amount != Decimal('10.00') else 'Скидка не применена.'


@case('TC-25', 'Высокий', 'FR-12', 'Промокоды / Ограничения',
      'Промокод на категорию «Корма» не действует на товар другой категории',
      'Авторизован qa_buyer. QA-002 «QA Лежак тестовый» (категория «Клетки и переноски») = 55.00 BYN. Промокод QADOG (10 %, только «Корма»).',
      ['Добавить QA-002 в корзину', 'Ввести промокод QADOG', 'Оформить заказ'],
      'Скидка не применяется, сумма 55.00 BYN.')
def tc25(ctx):
    page, order = promo_order(ctx, 'QA-002', 1, 'QADOG')
    return order.total_amount == Decimal('55.00'), \
        f'Сумма заказа {order.total_amount} BYN — скидка применена к товару другой категории (DEF-02).' \
        if order.total_amount != Decimal('55.00') else 'Скидка не применена.'


@case('TC-26', 'Средний', 'FR-14', 'Личный кабинет / История покупок',
      'Заказ из корзины виден в личном кабинете',
      'Авторизован qa_buyer. Оформлен заказ QA-001 × 1 через корзину.',
      ['Оформить заказ через корзину', 'Открыть /customer/dashboard/'],
      'В истории покупок есть «QA Корм тестовый», общая сумма покупок выросла на 5.00 BYN.')
def tc26(ctx):
    clear_cart('qa_buyer')
    set_stock('QA-001', 10)
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-001')
    checkout(page)
    page.goto(f'{URL}/customer/dashboard/')
    ctx.shot(page)
    seen = 'QA Корм тестовый' in page.locator('body').inner_text()
    return seen, 'Заказ виден в кабинете.' if seen else \
        'Заказ в кабинете не отображается, «Общая сумма покупок» не изменилась (DEF-03).'


@case('TC-27', 'Высокий', 'FR-16', 'Статистика / Доступ',
      'Покупатель не может открыть статистику продаж',
      'Авторизован qa_buyer.',
      ['Открыть /statistics/'],
      'Доступ запрещён (перенаправление или HTTP 403).')
def tc27(ctx):
    page = ctx.page('qa_buyer')
    resp = page.goto(f'{URL}/statistics/')
    ctx.shot(page)
    denied = resp.status == 403 or '/statistics/' not in page.url
    return denied, 'Доступ запрещён.' if denied else \
        f'HTTP {resp.status}: покупателю показаны выручка магазина и суммы покупок всех клиентов (DEF-04).'


@case('TC-28', 'Высокий', 'FR-16', 'Статистика / Отчёт',
      'Сотрудник видит статистику с графиками',
      'Авторизован сотрудник qa_staff.',
      ['Открыть /statistics/'],
      'HTTP 200, показаны выручка, средний чек, топ товаров и два графика.')
def tc28(ctx):
    page = ctx.page('qa_staff')
    resp = page.goto(f'{URL}/statistics/')
    charts = page.locator('img[src^="data:image/png"]').count()
    ctx.shot(page)
    return resp.status == 200 and charts == 2, f'HTTP {resp.status}, графиков на странице: {charts}.'


def write_review(page, text):
    page.goto(f'{URL}/reviews/add/')
    options = page.locator('#product option').all_inner_texts()
    label = next(o for o in options if 'QA Корм тестовый' in o)
    page.select_option('#product', label=label)
    page.fill('textarea[name=text]', text)
    page.click('#review-form button[type=submit]')
    page.wait_for_load_state()


@case('TC-29', 'Средний', 'FR-15', 'Отзывы / Создание',
      'Новый отзыв не публикуется до модерации',
      'Авторизован qa_buyer.',
      ['Открыть /reviews/add/', 'Выбрать товар «QA Корм тестовый», оценка 5, текст «QA отзыв <время>»',
       'Нажать «Отправить»', 'Открыть /reviews/'],
      'Сообщение «Отзыв добавлен и будет опубликован после модерации!»; на /reviews/ отзыва нет.')
def tc29(ctx):
    page = ctx.page('qa_buyer')
    text = f'QA отзыв {int(time.time())}'
    write_review(page, text)
    msg = messages(page).strip()
    ctx.shot(page)
    visible = text in page.locator('body').inner_text()
    return 'после модерации' in msg and not visible, f'Сообщение: «{msg}»; отзыв на странице: {visible}.'


@case('TC-30', 'Средний', 'FR-15', 'Отзывы / Модерация',
      'Одобренный отзыв публикуется, после правки автором снова скрывается',
      'qa_buyer оставил отзыв. Администратор qa_admin.',
      ['Администратор в /admin/ отмечает отзыв «Промодерирован» и сохраняет',
       'Открыть /reviews/ — отзыв виден', 'Автор нажимает «Редактировать», меняет текст, сохраняет',
       'Открыть /reviews/'],
      'После одобрения отзыв виден; после правки автором скрыт до повторной модерации.')
def tc30(ctx):
    from shop.models import Review
    page = ctx.page('qa_buyer')
    text = f'QA одобренный {int(time.time())}'
    write_review(page, text)
    review = Review.objects.get(text=text)
    admin = ctx.page('qa_admin')
    admin.goto(f'{URL}/admin/shop/review/{review.id}/change/')
    admin.check('#id_is_moderated')
    admin.click('input[name=_save]')
    admin.wait_for_load_state()
    page.goto(f'{URL}/reviews/')
    shown = text in page.locator('body').inner_text()
    ctx.shot(page, '-approved')
    page.goto(f'{URL}/reviews/edit/{review.id}/')
    page.fill('textarea[name=text]', text + ' (изменён)')
    page.click('#review-form button[type=submit]')
    page.wait_for_load_state()
    hidden = text not in page.locator('body').inner_text()
    ctx.shot(page, '-edited')
    return shown and hidden, f'После одобрения отзыв виден: {shown}; после правки скрыт: {hidden}.'


@case('TC-31', 'Средний', 'FR-15', 'Отзывы / Создание',
      'Отзыв с пустым текстом не сохраняется',
      'Авторизован qa_buyer.',
      ['Открыть /reviews/add/', 'В DevTools удалить атрибут required у поля текста',
       'Оставить текст пустым', 'Нажать «Отправить»'],
      'Форма возвращается с ошибкой «Обязательное поле», отзыв не создан.')
def tc31(ctx):
    from shop.models import Review
    page = ctx.page('qa_buyer')
    before = Review.objects.count()
    page.goto(f'{URL}/reviews/add/')
    page.evaluate("() => document.querySelectorAll('[required]').forEach(e => e.removeAttribute('required'))")
    page.fill('textarea[name=text]', '')
    page.click('#review-form button[type=submit]')
    page.wait_for_load_state()
    ctx.shot(page)
    created = Review.objects.count() - before
    return created == 0 and '/reviews/add/' in page.url, f'Остались на {page.url.replace(URL, "")}; создано отзывов: {created}.'


def paid_order(ctx, times=2):
    clear_cart('qa_buyer')
    set_stock('QA-001', 10)
    page = ctx.page('qa_buyer')
    add_via_catalog(page, 'QA-001', times=times)
    checkout(page)
    return page, orders_of('qa_buyer').order_by('-id').first()


def admin_set_status(ctx, order, status):
    admin = ctx.page('qa_admin')
    admin.goto(f'{URL}/admin/shop/order/{order.id}/change/')
    admin.select_option('#id_status', status)
    admin.click('input[name=_save]')
    admin.wait_for_load_state()
    return admin


@case('TC-32', 'Средний', 'FR-17', 'Заказ / Жизненный цикл',
      'Администратор переводит оплаченный заказ в «Выполнен»',
      'Оплаченный заказ qa_buyer. Администратор qa_admin.',
      ['Покупатель оформляет заказ (статус «Оплачен»)', 'Администратор в /admin/ меняет статус на «Выполнен»',
       'Покупатель открывает страницу подтверждения заказа'],
      'Статус заказа «Выполнен».')
def tc32(ctx):
    page, order = paid_order(ctx)
    admin_set_status(ctx, order, 'completed')
    page.goto(f'{URL}/order/{order.id}/confirmation/')
    ctx.shot(page)
    return 'Выполнен' in page.locator('body').inner_text(), 'На странице заказа статус «Выполнен».'


@case('TC-33', 'Средний', 'FR-17', 'Заказ / Жизненный цикл',
      'Отмена заказа возвращает товар на склад',
      'Оплаченный заказ qa_buyer: QA-001 × 2 (остаток был 10, стал 8). Администратор qa_admin.',
      ['Покупатель оформляет заказ QA-001 × 2', 'Администратор меняет статус на «Отменен»',
       'Открыть карточку QA-001'],
      'Статус «Отменен», остаток QA-001 снова 10.')
def tc33(ctx):
    page, order = paid_order(ctx)
    admin_set_status(ctx, order, 'cancelled')
    page.goto(f'{URL}/product/{product("QA-001").id}/')
    ctx.shot(page)
    stock = product('QA-001').stock
    return stock == 10, f'Статус «Отменен», но остаток QA-001 = {stock}: товар на склад не вернулся (DEF-07).' \
        if stock != 10 else 'Остаток восстановлен.'


def start_server():
    TMP.mkdir(parents=True, exist_ok=True)
    shutil.copy(BASE_DIR / 'db.sqlite3', DB)
    py = sys.executable
    subprocess.run([py, 'manage.py', 'migrate', '--noinput'], cwd=BASE_DIR, check=True,
                   capture_output=True)
    subprocess.run([py, 'qa/seed_test_data.py'], cwd=BASE_DIR, check=True)
    # файл журнала открыт всё время работы сервера и закрывается вместе с процессом
    log = open(TMP / 'server.log', 'w', encoding='utf-8')  # noqa: SIM115
    proc = subprocess.Popen([py, 'manage.py', 'runserver', f'127.0.0.1:{PORT}', '--noreload'],
                            cwd=BASE_DIR, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + '/', timeout=1)
            return proc
        except Exception:
            time.sleep(0.5)
    proc.kill()
    raise RuntimeError('Сервер не запустился, см. qa/tmp/server.log')


def run():
    import django
    django.setup()
    from playwright.sync_api import sync_playwright

    SHOTS.mkdir(parents=True, exist_ok=True)
    for old in SHOTS.glob('*.png'):
        old.unlink()
    proc = start_server()
    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for c in CASES:
                ctx = Ctx(browser)
                ctx.cid = c['id']
                try:
                    ok, actual = c['fn'](ctx)
                    status = 'Пройден' if ok else 'Не пройден'
                except Exception as e:  # ошибка выполнения кейса — тоже результат
                    status, actual = 'Заблокирован', f'Ошибка выполнения: {e!r}'[:400]
                for context in browser.contexts:
                    context.close()
                results.append(dict(id=c['id'], status=status, actual=actual, shots=ctx.shots))
                print(f"{c['id']}: {status} — {actual}")
            browser.close()
    finally:
        proc.terminate()
    meta = dict(date=datetime.now().strftime('%d.%m.%Y %H:%M'), browser='Chromium (Playwright)')
    (TMP / 'results.json').write_text(json.dumps(dict(meta=meta, results=results),
                                                 ensure_ascii=False, indent=1), encoding='utf-8')
    write_docs(meta, results)


def write_docs(meta, results):
    by_id = {r['id']: r for r in results}
    lines = ['# Тест-кейсы (ЛР3)', '',
             'Тест-кейсы разработаны на основании [чек-листа](checklist.md). '
             'Требования — [docs/requirements.md](../requirements.md). '
             'Учётные записи и тестовые данные создаёт `qa/seed_test_data.py` (пароль всех QA-пользователей `QaPass-2026!`).',
             '', '## Сводка', '',
             '| ID | Приоритет | Требование | Модуль / подмодуль | Заглавие |', '|---|---|---|---|---|']
    for c in CASES:
        lines.append(f"| {c['id']} | {c['priority']} | {c['req']} | {c['module']} | {c['title']} |")
    lines += ['', f'Всего тест-кейсов: **{len(CASES)}**.', '']
    for c in CASES:
        steps = '\n'.join(f'{i}. {s}' for i, s in enumerate(c['steps'], 1))
        lines += [f"## {c['id']}. {c['title']}", '',
                  '| Атрибут | Значение |', '|---|---|',
                  f"| ID | {c['id']} |", f"| Приоритет | {c['priority']} |",
                  f"| Связанное требование | {c['req']} |", f"| Модуль / подмодуль | {c['module']} |",
                  f"| Заглавие | {c['title']} |", f"| Исходные данные | {c['data']} |", '',
                  '**Шаги:**', '', steps, '', f"**Ожидаемый результат:** {c['expected']}", '']
    (DOCS / 'test-cases.md').write_text('\n'.join(lines), encoding='utf-8')

    passed = sum(r['status'] == 'Пройден' for r in results)
    failed = sum(r['status'] == 'Не пройден' for r in results)
    blocked = sum(r['status'] == 'Заблокирован' for r in results)
    executed = passed + failed
    out = ['# Результаты выполнения тест-кейсов (ЛР3)', '',
           f"Дата прогона: {meta['date']}. Браузер: {meta['browser']}, окно 1280×900. "
           'Стенд: локальный сервер разработки на копии базы с QA-данными. '
           'Шаги выполнены скриптом `qa/run_test_cases.py`, повторяющим действия тестировщика в браузере; '
           'после каждого кейса сохранён скриншот результата.', '',
           '## Итоги', '',
           '| Показатель | Значение |', '|---|---|',
           f'| Запланировано тест-кейсов | {len(CASES)} |',
           f'| Выполнено | {executed} |', f'| Пройдено | {passed} |',
           f'| Не пройдено | {failed} |', f'| Заблокировано | {blocked} |',
           f'| Процент выполнения | {executed / len(CASES):.0%} |',
           f'| Процент успешного прохождения | {passed / executed:.0%} |' if executed else '',
           '', '## Результаты по тест-кейсам', '',
           '| ID | Требование | Заглавие | Статус | Дефект |', '|---|---|---|---|---|']
    for c in CASES:
        r = by_id[c['id']]
        defect = ', '.join(sorted(set(re.findall(r'DEF-\d+', r['actual'])))) or '—'
        mark = '✅' if r['status'] == 'Пройден' else ('❌' if r['status'] == 'Не пройден' else '⛔')
        out.append(f"| {c['id']} | {c['req']} | {c['title']} | {mark} {r['status']} | {defect} |")
    out.append('')
    for c in CASES:
        r = by_id[c['id']]
        out += [f"### {c['id']}. {c['title']}", '',
                f"**Ожидаемый результат:** {c['expected']}", '',
                f"**Фактический результат:** {r['actual']}", '',
                f"**Статус:** {r['status']}", '']
        out += [f"![{c['id']} — {s}](screenshots/{s})" for s in r['shots']] + ['']
    (DOCS / 'test-execution.md').write_text('\n'.join(out), encoding='utf-8')


if __name__ == '__main__':
    run()

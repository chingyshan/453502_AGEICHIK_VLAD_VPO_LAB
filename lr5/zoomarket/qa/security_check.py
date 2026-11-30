"""Базовые проверки безопасности (ЛР4, п. 3).

1. Доступ в авторизованную зону без авторизации по прямому URL (веб и API).
2. IDOR: подмена идентификатора в URL — доступ к чужим заказам, корзине, отзывам.
3. Сообщения об ошибках не раскрывают стек, пути, SQL (режимы DEBUG=True и DEBUG=False).
4. Логирование основных операций и ошибок (файл shop.log).
5. Дополнительно: CSRF — изменение данных GET-запросом и POST без токена.

Запуск:  venv\\Scripts\\python.exe qa\\security_check.py
Результат: docs/lr4/security/security-report.md и файлы-доказательства в той же папке.
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
TMP = BASE / 'qa' / 'tmp'
DB = TMP / 'security.sqlite3'
OUT = BASE / 'docs' / 'lr4' / 'security'
PORT = 8004
URL = f'http://localhost:{PORT}'
PASSWORD = 'QaPass-2026!'
LOG = BASE / 'shop.log'

os.environ['ZOOMARKET_DB'] = str(DB)
os.environ['DJANGO_SETTINGS_MODULE'] = 'zoomarket.settings'
sys.path.insert(0, str(BASE))

rows = []      # (группа, проверка, ожидание, факт, ок)


def record(group, check, expected, actual, ok):
    rows.append((group, check, expected, actual, ok))
    print('✅' if ok else '❌', group, '|', check, '|', actual)


def start(debug=True):
    env = dict(os.environ, DEBUG='true' if debug else 'false',
               ALLOWED_HOSTS='localhost,127.0.0.1')
    proc = subprocess.Popen([sys.executable, 'manage.py', 'runserver', f'127.0.0.1:{PORT}',
                             '--noreload'], cwd=BASE, env=env, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            requests.get(URL + '/accounts/login/', timeout=1)
            return proc
        except Exception:
            time.sleep(0.5)
    raise RuntimeError('сервер не запустился')


def web_session(username):
    s = requests.Session()
    s.get(f'{URL}/accounts/login/')
    s.post(f'{URL}/accounts/login/', data={'username': username, 'password': PASSWORD,
                                           'csrfmiddlewaretoken': s.cookies['csrftoken']},
           headers={'Referer': f'{URL}/accounts/login/'})
    assert 'sessionid' in s.cookies, f'вход {username} не выполнен'
    return s


def api_token(username):
    return requests.post(f'{URL}/api/auth/login/',
                         json={'username': username, 'password': PASSWORD}).json()['token']


def where(resp):
    return resp.headers.get('Location', '') if resp.is_redirect else f'HTTP {resp.status_code}'


def check_anonymous(ids):
    web = ['/cart/', '/checkout/', '/customer/dashboard/', '/employee/dashboard/',
           '/statistics/', '/reviews/add/', f"/order/{ids['order']}/confirmation/",
           f"/reviews/edit/{ids['review']}/", '/admin/']
    for path in web:
        r = requests.get(URL + path, allow_redirects=False)
        ok = r.status_code == 302 and 'login' in r.headers.get('Location', '')
        record('1. Доступ без авторизации', f'GET {path}', 'редирект на страницу входа',
               where(r), ok)
    api = ['/api/cart/', '/api/orders/', f"/api/orders/{ids['order']}/", '/api/statistics/']
    for path in api:
        r = requests.get(URL + path)
        record('1. Доступ без авторизации', f'GET {path} (API без токена)', '401',
               f'HTTP {r.status_code}', r.status_code == 401)
    r = requests.get(URL + '/api/cart/', headers={'Authorization': 'Token ' + '0' * 40})
    record('1. Доступ без авторизации', 'GET /api/cart/ с поддельным токеном', '401',
           f'HTTP {r.status_code}', r.status_code == 401)


def check_idor(ids):
    buyer = web_session('qa_buyer')
    r = buyer.get(f"{URL}/order/{ids['order']}/confirmation/", allow_redirects=False)
    record('2. IDOR', f"Чужой заказ /order/{ids['order']}/confirmation/ (id чужого заказа)",
           'отказ', where(r), r.status_code == 302)
    r = buyer.get(f"{URL}/order/{ids['order'] + 1000}/confirmation/", allow_redirects=False)
    record('2. IDOR', 'Несуществующий заказ (перебор id)', '404', where(r), r.status_code == 404)

    from shop.models import CartItem, Review
    item = CartItem.objects.get(pk=ids['cart_item'])
    buyer.get(f"{URL}/cart/update/{ids['cart_item']}/increase/")
    buyer.get(f"{URL}/cart/remove/{ids['cart_item']}/")
    still = CartItem.objects.filter(pk=ids['cart_item'], quantity=item.quantity).exists()
    record('2. IDOR', 'Изменение и удаление позиции чужой корзины (/cart/update, /cart/remove)',
           'позиция не изменилась', 'позиция цела' if still else 'позиция изменена', still)
    r = buyer.get(f"{URL}/reviews/edit/{ids['review']}/", allow_redirects=False)
    record('2. IDOR', 'Редактирование чужого отзыва', 'отказ', where(r), r.status_code == 302)
    buyer.get(f"{URL}/reviews/delete/{ids['review']}/")
    exists = Review.objects.filter(pk=ids['review']).exists()
    record('2. IDOR', 'Удаление чужого отзыва', 'отзыв не удалён',
           'отзыв на месте' if exists else 'отзыв удалён', exists)

    token = api_token('qa_buyer')
    h = {'Authorization': f'Token {token}'}
    r = requests.get(f"{URL}/api/orders/{ids['order']}/", headers=h)
    record('2. IDOR', f"API: GET /api/orders/{ids['order']}/ чужого заказа", '404',
           f'HTTP {r.status_code}', r.status_code == 404)
    r = requests.patch(f"{URL}/api/cart/items/{ids['cart_item']}/", headers=h, json={'quantity': 9})
    record('2. IDOR', 'API: PATCH чужой позиции корзины', '404', f'HTTP {r.status_code}',
           r.status_code == 404)
    r = requests.patch(f"{URL}/api/orders/{ids['order']}/status/", headers=h,
                       json={'status': 'cancelled'})
    record('2. IDOR', 'API: покупатель меняет статус заказа', '403', f'HTTP {r.status_code}',
           r.status_code == 403)
    r = buyer.get(f'{URL}/statistics/', allow_redirects=False)
    record('2. IDOR', 'Покупатель открывает /statistics/ (суммы покупок всех клиентов)',
           'отказ', where(r), r.status_code != 200)


LEAKS = {
    'стек вызовов': r'Traceback',
    'пути на сервере': r'[A-Z]:\\\\|[A-Z]:\\[^\s<]*zoomarket',
    'SQL / СУБД': r'sqlite3|CHECK constraint|SELECT |INSERT ',
    'настройки Django': r'DJANGO_SETTINGS_MODULE|INSTALLED_APPS',
    'список маршрутов': r'URLconf|urlpatterns',
}


def leaks(text):
    return [name for name, rx in LEAKS.items() if re.search(rx, text)]


def trigger_500():
    """Сценарий DEF-01: остаток уменьшился после добавления в корзину → HTTP 500."""
    from shop.models import Product
    s = web_session('qa_regular')
    product = Product.objects.get(article='QA-004')
    Product.objects.filter(pk=product.pk).update(stock=1)
    s.get(f'{URL}/cart/add/{product.id}/')
    Product.objects.filter(pk=product.pk).update(stock=0)
    s.get(f'{URL}/checkout/')
    r = s.post(f'{URL}/checkout/', data={'customer_name': 'Вера', 'customer_phone':
                                         '+375 (29) 123-45-67',
                                         'csrfmiddlewaretoken': s.cookies['csrftoken']},
               headers={'Referer': f'{URL}/checkout/'})
    from shop.models import CartItem
    CartItem.objects.filter(cart__user__username='qa_regular').delete()
    Product.objects.filter(pk=product.pk).update(stock=1)
    return r


def check_disclosure(mode):
    r = requests.get(f'{URL}/no-such-page/')
    found = leaks(r.text)
    (OUT / f'evidence-404-{mode}.html').write_text(r.text, encoding='utf-8')
    record('3. Раскрытие информации', f'Страница 404 ({mode})', 'нет технических деталей',
           f'HTTP {r.status_code}; ' + (', '.join(found) if found else 'деталей нет'), not found)
    r = trigger_500()
    found = leaks(r.text)
    (OUT / f'evidence-500-{mode}.html').write_text(r.text, encoding='utf-8')
    record('3. Раскрытие информации', f'Страница 500 ({mode})', 'нет технических деталей',
           f'HTTP {r.status_code}; ' + (', '.join(found) if found else 'деталей нет'), not found)
    if mode == 'DEBUG=True':
        r = requests.post(f'{URL}/accounts/login/', data={'username': 'qa_buyer', 'password': 'x'})
        r2 = requests.post(f'{URL}/api/auth/login/', json={'username': 'nobody', 'password': 'x'})
        r3 = requests.post(f'{URL}/api/auth/login/', json={'username': 'qa_buyer', 'password': 'x'})
        same = r2.json() == r3.json()
        record('3. Раскрытие информации', 'Сообщение о неверном входе не выдаёт, существует ли логин',
               'одинаковый ответ', 'ответы одинаковые' if same else 'ответы различаются', same)
        r = requests.post(f'{URL}/api/orders/', json={}, headers={
            'Authorization': f"Token {api_token('qa_buyer')}"})
        found = leaks(r.text)
        record('3. Раскрытие информации', 'Ошибка валидации API (400)', 'нет технических деталей',
               f'HTTP {r.status_code}; ' + (', '.join(found) if found else 'деталей нет'), not found)


def check_logging(ids):
    start_size = LOG.stat().st_size if LOG.exists() else 0
    ops = {}
    s = requests.Session()
    s.get(f'{URL}/accounts/login/')
    s.post(f'{URL}/accounts/login/', data={'username': 'qa_buyer', 'password': 'wrong',
                                           'csrfmiddlewaretoken': s.cookies['csrftoken']},
           headers={'Referer': f'{URL}/accounts/login/'})
    ops['Неудачный вход (qa_buyer)'] = r'qa_buyer|неудач|failed|login'
    buyer = web_session('qa_buyer')
    ops['Успешный вход (qa_buyer)'] = r'вход|login|qa_buyer'
    from shop.models import Product
    buyer.get(f"{URL}/cart/add/{Product.objects.get(article='QA-001').id}/")
    buyer.get(f'{URL}/checkout/')
    buyer.post(f'{URL}/checkout/', data={'customer_name': 'Анна', 'customer_phone':
                                         '+375 (29) 123-45-67',
                                         'csrfmiddlewaretoken': buyer.cookies['csrftoken']},
               headers={'Referer': f'{URL}/checkout/'})
    ops['Оформление заказа'] = r'[Зз]аказ|order'
    token = api_token('qa_admin')
    requests.patch(f"{URL}/api/orders/{ids['order']}/status/", json={'status': 'completed'},
                   headers={'Authorization': f'Token {token}'})
    ops['Смена статуса заказа администратором'] = r'статус|status'
    requests.get(f'{URL}/no-such-page/')
    ops['Ошибка 404'] = r'Not Found: /no-such-page/'
    trigger_500()
    ops['Ошибка 500 (исключение)'] = r'Internal Server Error: /checkout/'
    time.sleep(1)
    text = LOG.read_bytes()[start_size:].decode('utf-8', errors='replace') if LOG.exists() else ''
    (OUT / 'evidence-shop-log.txt').write_text(text, encoding='utf-8')
    app_lines = [line for line in text.splitlines() if ' views ' in line or ' shop' in line]
    for op, rx in ops.items():
        if op.startswith('Ошибка'):
            ok = bool(re.search(rx, text))
        else:
            ok = any(re.search(rx, line) for line in app_lines)
        record('4. Логирование', op, 'запись в shop.log', 'есть запись' if ok else 'записи нет', ok)
    fmt = re.search(r'^(ERROR|WARNING|INFO) \d{4}-\d\d-\d\d [\d:,]+ \w+ ', text, re.M)
    record('4. Логирование', 'Формат записи: уровень, время, модуль', 'есть',
           'есть' if fmt else 'нет', bool(fmt))


def check_csrf(ids):
    from shop.models import Review
    from django.contrib.auth.models import User
    own = Review.objects.create(author=User.objects.get(username='qa_buyer'), rating=5,
                                text='CSRF-проверка')
    buyer = web_session('qa_buyer')
    buyer.get(f'{URL}/reviews/delete/{own.id}/')
    deleted = not Review.objects.filter(pk=own.id).exists()
    record('5. CSRF', 'Удаление своего отзыва GET-запросом (ссылкой с чужого сайта)',
           'отказ (405)', 'отзыв удалён' if deleted else 'отказ', not deleted)
    r = buyer.post(f'{URL}/reviews/add/', data={'rating': 5, 'text': 'без токена'})
    record('5. CSRF', 'POST формы без CSRF-токена', '403', f'HTTP {r.status_code}',
           r.status_code == 403)


def prepare():
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(BASE / 'db.sqlite3', DB)
    subprocess.run([sys.executable, 'manage.py', 'migrate', '--noinput'], cwd=BASE, check=True,
                   capture_output=True)
    subprocess.run([sys.executable, 'qa/seed_test_data.py'], cwd=BASE, check=True)
    import django
    django.setup()
    from decimal import Decimal
    from django.contrib.auth.models import User
    from shop.models import Cart, CartItem, Order, Product, Review
    other = User.objects.get(username='qa_buyer2')
    order = Order.objects.create(user=other, total_amount=Decimal('5'), status='paid',
                                 customer_name='Борис', customer_phone='+375 (29) 111-22-33')
    cart, _ = Cart.objects.get_or_create(user=other)
    item = CartItem.objects.create(cart=cart, product=Product.objects.get(article='QA-001'))
    review = Review.objects.create(author=other, rating=4, text='Чужой отзыв')
    return {'order': order.id, 'cart_item': item.id, 'review': review.id}


def report():
    lines = ['# Базовые проверки безопасности (ЛР4, п. 3)', '',
             'Сформировано скриптом `qa/security_check.py` на копии базы с QA-данными. '
             'Доказательства (HTML страниц ошибок, фрагмент журнала) лежат рядом с отчётом.', '',
             f'Итого проверок: {len(rows)}, пройдено: {sum(r[4] for r in rows)}, '
             f'не пройдено: {sum(not r[4] for r in rows)}.', '']
    group = None
    for g, check, exp, act, ok in rows:
        if g != group:
            lines += ['', f'## {g}', '', '| Проверка | Ожидается | Фактически | Итог |',
                      '|---|---|---|---|']
            group = g
        lines.append(f'| {check} | {exp} | {act} | {"✅" if ok else "❌"} |')
    (OUT / 'checks.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    ids = prepare()
    server = start(debug=True)
    try:
        check_anonymous(ids)
        check_idor(ids)
        check_disclosure('DEBUG=True')
        check_csrf(ids)
        check_logging(ids)
    finally:
        server.terminate()
        server.wait()
    server = start(debug=False)
    try:
        check_disclosure('DEBUG=False')
    finally:
        server.terminate()
    report()


if __name__ == '__main__':
    main()

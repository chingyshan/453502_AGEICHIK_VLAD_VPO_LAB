"""Проверка вёрстки и совместимости (ЛР4, п. 1).

Браузеры: Google Chrome, Microsoft Edge, Firefox, WebKit (движок Safari),
мобильная эмуляция Pixel 7 (Chrome) и iPhone 13 (Safari/WebKit).

Для каждой пары «браузер × страница» автоматически проверяется: HTTP 200, нет ошибок
в консоли (Console), нет ответов 4xx/5xx у ресурсов (Network), нет горизонтальной
прокрутки, есть favicon; плюс интерактивные проверки (ссылки меню, фокус в полях,
реакция на наведение, логотип ведёт на главную), адаптивность (ширина 1920/1280/768/375
и масштаб 200 %) и работа с «неудобными» данными (очень длинное и очень короткое
название, пустые списки, 120 товаров в каталоге). Скриншоты сохраняются для визуальной
оценки; итоговая таблица — docs/lr4/layout/compatibility.md.

Запуск:  venv\\Scripts\\python.exe qa\\layout_check.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from layout_firefox import FirefoxChecker

BASE = Path(__file__).resolve().parent.parent
TMP = BASE / 'qa' / 'tmp'
DB = TMP / 'layout.sqlite3'
OUT = BASE / 'docs' / 'lr4' / 'layout'
SHOTS = OUT / 'screenshots'
PORT = 8003
# localhost, а не 127.0.0.1: WebKit под Windows не сохраняет cookie сессии для IP-адреса
URL = f'http://localhost:{PORT}'
PASSWORD = 'QaPass-2026!'
LONG_NAME = 'QA Очень длинное название товара ' + 'сверхпрочныйнепромокаемыйлежакдлясобаккрупныхпород' * 3

os.environ['ZOOMARKET_DB'] = str(DB)
os.environ['DJANGO_SETTINGS_MODULE'] = 'zoomarket.settings'
os.environ['DJANGO_ALLOW_ASYNC_UNSAFE'] = 'true'
sys.path.insert(0, str(BASE))

BROWSERS = [
    ('Chrome', 'chromium', {'channel': 'chrome'}, {}),
    ('Edge', 'chromium', {'channel': 'msedge'}, {}),
    ('Firefox', 'selenium-firefox', {}, {}),   # установленный Firefox через Selenium
    ('WebKit (Safari)', 'webkit', {}, {}),
    ('Pixel 7 (Chrome)', 'chromium', {'channel': 'chrome'}, {'device': 'Pixel 7'}),
    ('iPhone 13 (эмуляция в Chrome)', 'chromium', {'channel': 'chrome'}, {'device': 'iPhone 13'}),
]

PAGES = [  # (код, путь, пользователь)
    ('home', '/', None),
    ('catalog', '/catalog/', None),
    ('product', '/product/{qa1}/', None),
    ('login', '/accounts/login/', None),
    ('register', '/accounts/register/', None),
    ('reviews', '/reviews/', None),
    ('cart', '/cart/', 'qa_buyer'),
    ('checkout', '/checkout/', 'qa_buyer'),
    ('dashboard', '/customer/dashboard/', 'qa_buyer'),
    ('statistics', '/statistics/', 'qa_staff'),
]

CHECKS = {
    'status': 'Страница открывается (HTTP 200)',
    'console': 'Нет ошибок в консоли (Console)',
    'network': 'Нет ответов 4xx/5xx у ресурсов (Network)',
    'overflow': 'Нет горизонтальной прокрутки (блоки помещаются в экран)',
    'favicon': 'Есть favicon',
    'nav': 'Ссылки меню кликабельны (переход в «Каталог»)',
    'focus': 'Фокус устанавливается в поле формы (логин)',
    'hover': 'Кнопка реагирует на наведение (меняется цвет)',
    'logo': 'Логотип ведёт на главную',
    'long_name': 'Очень длинное название не ломает карточку товара',
    'long_name_catalog': 'Очень длинное название не ломает таблицу каталога',
    'short_name': 'Название из одного символа отображается',
    'many_items': 'Каталог из 120+ товаров отображается полностью',
    'empty_cart': 'Пустая корзина: показано сообщение «Корзина пуста»',
    'empty_history': 'Пустая история покупок: страница без ошибок',
}


def prepare_data():
    """Копия базы + обычные QA-данные."""
    TMP.mkdir(parents=True, exist_ok=True)
    shutil.copy(BASE / 'db.sqlite3', DB)
    subprocess.run([sys.executable, 'manage.py', 'migrate', '--noinput'], cwd=BASE, check=True,
                   capture_output=True)
    subprocess.run([sys.executable, 'qa/seed_test_data.py'], cwd=BASE, check=True)
    import django
    django.setup()


def add_edge_data():
    """«Неудобные» данные: очень длинное и очень короткое название, 120 товаров."""
    from decimal import Decimal
    from shop.models import Category, Product
    feed = Category.objects.get(name='Корма')
    Product.objects.create(article='QA-LONG', name=LONG_NAME, base_price=Decimal('19.99'),
                           current_price=Decimal('19.99'), stock=3, category=feed,
                           description='Описание ' * 200)
    Product.objects.create(article='QA-S', name='Я', base_price=Decimal('1'),
                           current_price=Decimal('1'), stock=1, category=feed)
    Product.objects.bulk_create([
        Product(article=f'QA-BULK-{i:03d}', name=f'QA Товар для объёма №{i}',
                base_price=Decimal(i), current_price=Decimal(i), stock=i, category=feed)
        for i in range(1, 121)])


def start_server():
    # файл журнала открыт всё время работы сервера и закрывается вместе с процессом
    log = open(TMP / 'layout-server.log', 'w', encoding='utf-8')  # noqa: SIM115
    proc = subprocess.Popen([sys.executable, 'manage.py', 'runserver', f'127.0.0.1:{PORT}',
                             '--noreload'], cwd=BASE, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + '/', timeout=1)
            return proc
        except Exception:
            time.sleep(0.5)
    raise RuntimeError('Сервер не запустился')


def shot(page, name, full_page=True):
    height = page.evaluate('() => document.documentElement.scrollHeight')
    page.screenshot(path=str(SHOTS / name), full_page=full_page and height < 15000)


def device_args(p, opts):
    if 'device' in opts:
        args = dict(p.devices[opts['device']])
        args.pop('default_browser_type', None)
    else:
        args = {'viewport': {'width': 1280, 'height': 900}}
    args['locale'] = 'ru-RU'
    return args


def login(page, username):
    page.goto(f'{URL}/accounts/login/')
    page.fill('#id_username', username)
    page.fill('#id_password', PASSWORD)
    page.click('form button[type=submit]')
    page.wait_for_load_state()


def check_browser(p, label, engine, launch, opts, ids):
    browser = getattr(p, engine).launch(**launch)
    ctx_args = device_args(p, opts)
    res = {k: [] for k in CHECKS}
    notes = []
    slug = label.split()[0].lower()

    def new_page(user=None):
        context = browser.new_context(**ctx_args)
        page = context.new_page()
        page.errors = []
        page.on('console', lambda m: m.type == 'error' and page.errors.append(f'console: {m.text}'))
        page.on('pageerror', lambda e: page.errors.append(f'pageerror: {e}'))
        page.on('response', lambda r: r.status >= 400 and page.errors.append(
            f'network {r.status}: {r.url}'))
        if user:
            login(page, user)
            page.errors.clear()
        return page

    # на страницах cart/checkout в корзине покупателя лежит товар
    from shop.models import Cart, CartItem, Product
    for code, path, user in PAGES:
        page = new_page(user)
        if code in ('cart', 'checkout'):
            from django.contrib.auth.models import User
            c, _ = Cart.objects.get_or_create(user=User.objects.get(username='qa_buyer'))
            CartItem.objects.get_or_create(cart=c, product=Product.objects.get(article='QA-001'))
        resp = page.goto(URL + path.format(**ids))
        page.wait_for_load_state('networkidle')
        res['status'].append((code, resp.status == 200, f'HTTP {resp.status}'))
        console = [e for e in page.errors if not e.startswith('network')]
        network = [e for e in page.errors if e.startswith('network')]
        res['console'].append((code, not console, '; '.join(console)))
        res['network'].append((code, not network, '; '.join(network)))
        sw = [page.evaluate('() => document.documentElement.scrollWidth'), page.viewport_size['width']]
        res['overflow'].append((code, sw[0] <= sw[1] + 1, f'ширина документа {sw[0]} при окне {sw[1]}'))
        fav = page.locator('link[rel~="icon"]').count()
        res['favicon'].append((code, fav > 0, ''))
        shot(page, f'{slug}-{"m-" if "device" in opts else ""}{code}.png')
        page.context.close()

    page = new_page()
    page.goto(URL + '/')
    page.get_by_role('link', name='Каталог', exact=True).first.click()
    page.wait_for_load_state()
    res['nav'].append(('home', page.url.endswith('/catalog/'), page.url.replace(URL, '')))
    page.goto(URL + '/accounts/login/')
    page.click('#id_username')
    focused = page.evaluate('() => document.activeElement.id')
    res['focus'].append(('login', focused == 'id_username', f'activeElement = #{focused}'))
    if 'device' not in opts:
        btn = page.locator('form button.btn')
        before = btn.evaluate('e => getComputedStyle(e).backgroundColor')
        btn.hover()
        page.wait_for_timeout(300)   # дождаться CSS-перехода цвета
        after = btn.evaluate('e => getComputedStyle(e).backgroundColor')
        res['hover'].append(('login', before != after, f'{before} → {after}'))
    else:
        res['hover'].append(('login', None, 'на сенсорном экране наведения нет'))
    page.goto(URL + '/catalog/')
    logo = page.locator('header a[href="/"]').count()
    res['logo'].append(('header', logo > 0, 'в шапке нет ссылки на «/»' if not logo else ''))
    page.context.close()
    browser.close()
    return res, notes


def check_edge(p, label, engine, launch, opts, ids, res):
    """Проверки на «неудобных» данных (после add_edge_data)."""
    from shop.models import CartItem
    browser = getattr(p, engine).launch(**launch)
    ctx_args = device_args(p, opts)
    slug = label.split()[0].lower()

    def new_page(user=None):
        page = browser.new_context(**ctx_args).new_page()
        page.errors = []
        page.on('console', lambda m: m.type == 'error' and page.errors.append(f'console: {m.text}'))
        page.on('pageerror', lambda e: page.errors.append(f'pageerror: {e}'))
        if user:
            login(page, user)
        return page

    page = new_page()
    page.goto(f"{URL}/product/{ids['long']}/")
    over = page.evaluate("""() => [...document.querySelectorAll('.container *')].filter(
        e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX === 'visible'
        && e.clientWidth > 0).length""")
    sw = [page.evaluate('() => document.documentElement.scrollWidth'), page.viewport_size['width']]
    res['long_name'].append(('product', sw[0] <= sw[1] + 1,
                             f'ширина документа {sw[0]} при окне {sw[1]}, элементов с переполнением: {over}'))
    shot(page, f'{slug}-{"m-" if "device" in opts else ""}long-name.png', full_page=False)
    page.goto(f'{URL}/catalog/?search=QA')
    sw = [page.evaluate('() => document.documentElement.scrollWidth'), page.viewport_size['width']]
    res['long_name_catalog'].append(('catalog', sw[0] <= sw[1] + 1,
                                     f'ширина документа {sw[0]} при окне {sw[1]}'))
    shot(page, f'{slug}-{"m-" if "device" in opts else ""}long-name-catalog.png', full_page=False)
    page.goto(f"{URL}/product/{ids['short']}/")
    res['short_name'].append(('product', page.locator('h2', has_text='Я').count() > 0
                              or 'Я' in page.title(), ''))
    page.goto(f'{URL}/catalog/')
    rows = page.locator('tbody tr').count()
    res['many_items'].append(('catalog', rows >= 120, f'строк в таблице: {rows}'))
    page.context.close()

    page = new_page('qa_buyer')
    CartItem.objects.filter(cart__user__username='qa_buyer').delete()
    page.goto(URL + '/cart/')
    empty = 'пуста' in page.locator('body').inner_text().lower()
    res['empty_cart'].append(('cart', empty, ''))
    shot(page, f'{slug}-{"m-" if "device" in opts else ""}empty-cart.png', full_page=False)
    page.goto(URL + '/customer/dashboard/')
    res['empty_history'].append(('dashboard', not page.errors, '; '.join(page.errors)))
    page.context.close()
    browser.close()


def responsive(p, ids):
    """Ширина экрана и масштаб страницы (Chrome)."""
    browser = p.chromium.launch(channel='chrome')
    rows = []
    sizes = [('1920×1080', 1920, 1080, 1), ('1280×800', 1280, 800, 1), ('768×1024 (планшет)', 768, 1024, 1),
             ('375×812 (телефон)', 375, 812, 1), ('масштаб 200 % при 1280×800', 640, 400, 2)]
    for label, w, h, scale in sizes:
        context = browser.new_context(viewport={'width': w, 'height': h}, device_scale_factor=scale,
                                      locale='ru-RU')
        page = context.new_page()
        for code, path in [('home', '/'), ('catalog', '/catalog/'),
                           ('product', f"/product/{ids['qa1']}/")]:
            page.goto(URL + path)
            sw = [page.evaluate('() => document.documentElement.scrollWidth'), page.viewport_size['width']]
            name = f'responsive-{w}x{h}{"-zoom200" if scale == 2 else ""}-{code}.png'
            page.screenshot(path=str(SHOTS / name), full_page=False)
            rows.append((label, code, sw[0] <= sw[1] + 1, sw[0], sw[1], name))
        context.close()
    browser.close()
    return rows


def write_report(results, resp_rows, unavailable):
    labels = [b[0] for b in BROWSERS]
    lines = ['# Таблица совместимости «проверка × браузер»', '',
             'Сформирована скриптом `qa/layout_check.py`. ✅ — проверка пройдена на всех страницах, '
             '❌ — есть нарушение (подробности ниже), ➖ — неприменимо. Десктоп — окно 1280×900; '
             'мобильные — эмуляция устройства в Playwright (DevTools Device Mode).', '',
             '| Проверка | ' + ' | '.join(labels) + ' |', '|---' * (len(labels) + 1) + '|']
    details = []
    for key, title in CHECKS.items():
        cells = []
        for label in labels:
            if label in unavailable:
                cells.append('⛔')
                continue
            items = results[label][key]
            applicable = [i for i in items if i[1] is not None]
            if not applicable:
                cells.append('➖')
                continue
            bad = [i for i in applicable if not i[1]]
            cells.append('✅' if not bad else f'❌ {len(bad)}/{len(applicable)}')
            for code, _, info in bad:
                details.append(f'| {title} | {label} | {code} | {info} |')
        lines.append(f'| {title} | ' + ' | '.join(cells) + ' |')
    if unavailable:
        lines += ['', '⛔ — браузер не запустился: ' + '; '.join(
            f'{k}: `{v}`' for k, v in unavailable.items())]
    lines += ['', '## Нарушения по страницам', '', '| Проверка | Браузер | Страница | Подробности |',
              '|---|---|---|---|'] + (details or ['| — | — | — | нарушений нет |'])
    lines += ['', '## Адаптивность (Chrome): ширина экрана и масштаб', '',
              '| Размер | Страница | Без горизонтальной прокрутки | Ширина документа / окна | Скриншот |',
              '|---|---|---|---|---|']
    for label, code, ok, sw, iw, name in resp_rows:
        lines.append(f'| {label} | {code} | {"✅" if ok else "❌"} | {sw} / {iw} | '
                     f'[{name}](screenshots/{name}) |')
    (OUT / 'compatibility.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def fill_buyer_cart():
    from django.contrib.auth.models import User
    from shop.models import Cart, CartItem, Product
    cart, _ = Cart.objects.get_or_create(user=User.objects.get(username='qa_buyer'))
    CartItem.objects.get_or_create(cart=cart, product=Product.objects.get(article='QA-001'))


def clear_buyer_cart():
    from shop.models import CartItem
    CartItem.objects.filter(cart__user__username='qa_buyer').delete()


def main():
    from playwright.sync_api import sync_playwright
    SHOTS.mkdir(parents=True, exist_ok=True)
    for old in SHOTS.glob('*.png'):
        old.unlink()
    prepare_data()
    from shop.models import Product
    ids = {'qa1': Product.objects.get(article='QA-001').id}
    server = start_server()
    results, unavailable = {}, {}
    firefox = None
    try:
        with sync_playwright() as p:
            for label, engine, launch, opts in BROWSERS:
                print('Браузер:', label)
                try:
                    if engine == 'selenium-firefox':
                        firefox = FirefoxChecker(URL, PASSWORD, SHOTS).start()
                        results[label] = {k: [] for k in CHECKS}
                        firefox.check_pages(PAGES, ids, results[label], fill_buyer_cart)
                        continue
                    results[label], _ = check_browser(p, label, engine, launch, opts, ids)
                except Exception as e:   # браузер не установлен или его запуск заблокирован ОС
                    print('  не запустился:', str(e).splitlines()[0])
                    unavailable[label] = str(e).splitlines()[0]
            resp_rows = responsive(p, ids)
            add_edge_data()
            from shop.models import Product
            ids['long'] = Product.objects.get(article='QA-LONG').id
            ids['short'] = Product.objects.get(article='QA-S').id
            for label, engine, launch, opts in BROWSERS:
                if label in results:
                    print('Граничные данные:', label)
                    if engine == 'selenium-firefox':
                        firefox.check_edge(ids, results[label], clear_buyer_cart)
                        continue
                    check_edge(p, label, engine, launch, opts, ids, results[label])
    finally:
        if firefox:
            firefox.quit()
        server.terminate()
    (TMP / 'layout-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=1),
                                             encoding='utf-8')
    write_report(results, resp_rows, unavailable)
    print('Готово:', OUT / 'compatibility.md')


if __name__ == '__main__':
    main()

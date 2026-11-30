"""Проверки вёрстки в установленном Firefox через Selenium (ЛР4, п. 1).

Playwright-сборку Firefox Windows не запускает, поэтому для Firefox используется обычный
браузер из C:\\Program Files и Selenium WebDriver (geckodriver Selenium загружает сам).
Набор проверок тот же, что в layout_check.py:
- код ответа страницы и ресурсов — Performance API (responseStatus);
- ошибки консоли и JavaScript — WebDriver BiDi;
- горизонтальная прокрутка, favicon, меню, фокус, наведение, логотип, «неудобные» данные.
Вызывается из layout_check.py; результаты попадают в общую таблицу совместимости.
"""
import contextlib
import time

from selenium import webdriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support.ui import WebDriverWait

STATUS_JS = """return [
  (performance.getEntriesByType('navigation')[0] || {}).responseStatus || 0,
  performance.getEntriesByType('resource').filter(r => r.responseStatus >= 400)
    .map(r => r.responseStatus + ': ' + r.name)];"""
WIDTH_JS = 'return [document.documentElement.scrollWidth, window.innerWidth];'


class FirefoxChecker:
    def __init__(self, url, password, shots, width=1280, height=900):
        self.url, self.password, self.shots = url, password, shots
        self.width, self.height = width, height
        self.driver = None
        self.errors = []

    def start(self):
        options = Options()
        options.add_argument('-headless')
        options.enable_bidi = True
        options.set_preference('intl.accept_languages', 'ru-RU, ru')
        self.driver = webdriver.Firefox(options=options)
        self.driver.set_window_size(self.width, self.height)
        self.driver.script.add_console_message_handler(
            lambda m: m.level == 'error' and self.errors.append(f'console: {m.text}'))
        self.driver.script.add_javascript_error_handler(
            lambda e: self.errors.append(f'pageerror: {e.text}'))
        return self

    def quit(self):
        if self.driver:
            self.driver.quit()

    def fresh(self, user=None):
        """Новая «сессия»: очистка cookie, при необходимости вход."""
        self.driver.delete_all_cookies()
        self.driver.get(self.url + '/')
        self.driver.delete_all_cookies()
        if user:
            self.login(user)
        self.errors.clear()

    def login(self, username):
        d = self.driver
        d.get(self.url + '/accounts/login/')
        d.find_element(By.ID, 'id_username').send_keys(username)
        d.find_element(By.ID, 'id_password').send_keys(self.password)
        d.find_element(By.CSS_SELECTOR, 'form button[type=submit]').click()
        WebDriverWait(d, 10).until(lambda drv: '/accounts/login/' not in drv.current_url)

    def open(self, path):
        self.driver.get(self.url + path)
        WebDriverWait(self.driver, 10).until(
            lambda drv: drv.execute_script('return document.readyState') == 'complete')
        time.sleep(0.3)   # дать доставить события консоли по BiDi

    def width_ok(self):
        sw, iw = self.driver.execute_script(WIDTH_JS)
        return sw <= iw + 1, f'ширина документа {sw} при окне {iw}'

    def shot(self, name):
        self.driver.save_screenshot(str(self.shots / name))

    def check_pages(self, pages, ids, res, prepare_cart):
        for code, path, user in pages:
            self.fresh(user)
            if code in ('cart', 'checkout'):
                prepare_cart()
            self.open(path.format(**ids))
            status, bad = self.driver.execute_script(STATUS_JS)
            console = [e for e in self.errors]
            res['status'].append((code, status == 200, f'HTTP {status}'))
            res['console'].append((code, not console, '; '.join(console)))
            res['network'].append((code, not bad, '; '.join(bad)))
            ok, info = self.width_ok()
            res['overflow'].append((code, ok, info))
            fav = len(self.driver.find_elements(By.CSS_SELECTOR, 'link[rel~="icon"]'))
            res['favicon'].append((code, fav > 0, ''))
            self.shot(f'firefox-{code}.png')

        d = self.driver
        self.fresh()
        self.open('/')
        d.find_element(By.LINK_TEXT, 'Каталог').click()
        WebDriverWait(d, 10).until(lambda drv: drv.current_url.endswith('/catalog/'))
        res['nav'].append(('home', True, d.current_url.replace(self.url, '')))
        self.open('/accounts/login/')
        d.find_element(By.ID, 'id_username').click()
        focused = d.execute_script('return document.activeElement.id')
        res['focus'].append(('login', focused == 'id_username', f'activeElement = #{focused}'))
        btn = d.find_element(By.CSS_SELECTOR, 'form button.btn')
        before = btn.value_of_css_property('background-color')
        ActionChains(d).move_to_element(btn).perform()
        with contextlib.suppress(Exception):   # цвет может не измениться — это и проверяем
            WebDriverWait(d, 2).until(
                lambda _: btn.value_of_css_property('background-color') != before)
        after = btn.value_of_css_property('background-color')
        res['hover'].append(('login', before != after, f'{before} → {after}'))
        self.open('/catalog/')
        logo = len(d.find_elements(By.CSS_SELECTOR, 'header a[href="/"]'))
        res['logo'].append(('header', logo > 0, 'в шапке нет ссылки на «/»' if not logo else ''))

    def check_edge(self, ids, res, clear_cart):
        d = self.driver
        self.fresh()
        self.open(f"/product/{ids['long']}/")
        ok, info = self.width_ok()
        res['long_name'].append(('product', ok, info))
        self.shot('firefox-long-name.png')
        self.open('/catalog/?search=QA')
        ok, info = self.width_ok()
        res['long_name_catalog'].append(('catalog', ok, info))
        self.shot('firefox-long-name-catalog.png')
        self.open(f"/product/{ids['short']}/")
        res['short_name'].append(('product', 'Я' in d.find_element(By.TAG_NAME, 'body').text, ''))
        self.open('/catalog/')
        rows = len(d.find_elements(By.CSS_SELECTOR, 'tbody tr'))
        res['many_items'].append(('catalog', rows >= 120, f'строк в таблице: {rows}'))
        self.fresh('qa_buyer')
        clear_cart()
        self.open('/cart/')
        res['empty_cart'].append(('cart', 'пуста' in d.find_element(By.TAG_NAME, 'body').text.lower(), ''))
        self.shot('firefox-empty-cart.png')
        self.errors.clear()
        self.open('/customer/dashboard/')
        res['empty_history'].append(('dashboard', not self.errors, '; '.join(self.errors)))

"""Собирает Postman-коллекцию и окружение для REST API ZOOMARKET (ЛР4).

    python qa\\postman\\build_collection.py

Результат: ZOOMARKET.postman_collection.json, ZOOMARKET.local.postman_environment.json.
Запросы выполняются по порядку: токены и идентификаторы из ответов сохраняются
в переменные коллекции и используются в следующих запросах (связывание запросов).
Данные для прогона создаёт qa/seed_test_data.py (пользователи qa_*, товары QA-*, промокод QA10).
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PASSWORD = 'QaPass-2026!'


def request(name, method, path, token=None, body=None, tests='', pre=''):
    headers = [{'key': 'Content-Type', 'value': 'application/json'}]
    if token:
        headers.append({'key': 'Authorization', 'value': f'Token {{{{{token}}}}}'})
    item = {
        'name': name,
        'request': {
            'method': method,
            'header': headers,
            'url': {'raw': '{{baseUrl}}' + path, 'host': ['{{baseUrl}}'],
                    'path': [p for p in path.split('?')[0].strip('/').split('/') if p] + [''],
                    **({'query': [{'key': k, 'value': v} for k, v in
                                  (q.split('=') for q in path.split('?')[1].split('&'))]}
                       if '?' in path else {})},
        },
        'event': [{'listen': 'test', 'script': {'type': 'text/javascript',
                                                'exec': tests.strip().splitlines()}}],
    }
    if pre:
        item['event'].append({'listen': 'prerequest', 'script': {
            'type': 'text/javascript', 'exec': pre.strip().splitlines()}})
    if body is not None:
        item['request']['body'] = {'mode': 'raw', 'raw': json.dumps(body, ensure_ascii=False,
                                                                   indent=2),
                                   'options': {'raw': {'language': 'json'}}}
    return item


def status(code):
    return f"pm.test('HTTP {code}', () => pm.response.to.have.status({code}));\n"


def login(name, user, var, role):
    return request(f'Вход: {name}', 'POST', '/api/auth/login/',
                   body={'username': user, 'password': PASSWORD}, tests=status(200) + f"""
const body = pm.response.json();
pm.test('Структура: token и user', () => {{
    pm.expect(body).to.have.keys('token', 'user');
    pm.expect(body.user).to.have.keys('id', 'username', 'role');
}});
pm.test('Токен — строка из 40 символов', () => pm.expect(body.token).to.be.a('string').with.lengthOf(40));
pm.test('Роль {role}', () => pm.expect(body.user.role).to.eql('{role}'));
pm.collectionVariables.set('{var}', body.token);
""")


auth = {'name': '1. Авторизация', 'item': [
    login('покупатель', 'qa_buyer', 'buyerToken', 'customer'),
    login('второй покупатель', 'qa_buyer2', 'buyer2Token', 'customer'),
    login('сотрудник', 'qa_staff', 'staffToken', 'employee'),
    login('администратор', 'qa_admin', 'adminToken', 'admin'),
    request('Вход: неверный пароль (негатив)', 'POST', '/api/auth/login/',
            body={'username': 'qa_buyer', 'password': 'wrong'}, tests=status(400) + """
pm.test('Токен не выдан, есть сообщение', () => {
    pm.expect(pm.response.json()).to.not.have.property('token');
    pm.expect(pm.response.json().detail).to.eql('Неверный логин или пароль.');
});"""),
    request('Вход: пустое тело (негатив)', 'POST', '/api/auth/login/', body={},
            tests=status(400)),
]}

catalog = {'name': '2. Каталог', 'item': [
    request('Список товаров (без авторизации)', 'GET', '/api/products/', tests=status(200) + """
const items = pm.response.json();
pm.test('Ответ — непустой массив', () => pm.expect(items).to.be.an('array').that.is.not.empty);
pm.test('У каждого товара поля id, article, name, category, price, stock', () => {
    items.forEach(p => pm.expect(p).to.have.keys('id', 'article', 'name', 'category', 'price', 'stock'));
});
const byArticle = a => items.find(p => p.article === a);
pm.test('QA-001: цена 5.00, остаток 10', () => {
    pm.expect(byArticle('QA-001').price).to.eql('5.00');
    pm.expect(byArticle('QA-001').stock).to.eql(10);
});
pm.collectionVariables.set('productId', byArticle('QA-001').id);
pm.collectionVariables.set('outOfStockId', byArticle('QA-003').id);
"""),
    request('Поиск и сортировка по убыванию цены', 'GET', '/api/products/?search=QA&sort=price_desc',
            tests=status(200) + """
const prices = pm.response.json().map(p => parseFloat(p.price));
pm.test('Найдено 4 товара QA', () => pm.expect(prices).to.have.lengthOf(4));
pm.test('Цены не возрастают', () => prices.slice(1).forEach((p, i) => pm.expect(p).to.be.at.most(prices[i])));
"""),
    request('Нечисловой фильтр цены (негатив)', 'GET', '/api/products/?min_price=abc',
            tests=status(200) + """
pm.test('Фильтр проигнорирован, вернулся массив', () => pm.expect(pm.response.json()).to.be.an('array').that.is.not.empty);"""),
    request('Карточка товара', 'GET', '/api/products/{{productId}}/', tests=status(200) + """
const p = pm.response.json();
pm.test('Это запрошенный товар', () => pm.expect(p.id).to.eql(pm.collectionVariables.get('productId')));
pm.test('Есть описание и массив отзывов', () => {
    pm.expect(p).to.have.property('description');
    pm.expect(p.reviews).to.be.an('array');
});"""),
    request('Несуществующий товар (негатив)', 'GET', '/api/products/999999/', tests=status(404) + """
pm.test('Есть поле detail', () => pm.expect(pm.response.json()).to.have.property('detail'));"""),
]}

cart = {'name': '3. Корзина', 'item': [
    request('Корзина без токена (негатив)', 'GET', '/api/cart/', tests=status(401)),
    request('Корзина сотрудника (негатив)', 'GET', '/api/cart/', token='staffToken',
            tests=status(403) + """
pm.test('Сообщение о роли', () => pm.expect(pm.response.json().detail).to.eql('Доступно только покупателям.'));"""),
    request('Добавить товар × 2', 'POST', '/api/cart/items/', token='buyerToken',
            body={'product_id': '{{productId}}', 'quantity': 2}, tests=status(201) + """
const item = pm.response.json();
pm.test('Структура позиции', () => pm.expect(item).to.have.keys('id', 'product_id', 'product_name', 'price', 'quantity', 'total'));
pm.test('Количество 2, сумма 10.00', () => {
    pm.expect(item.quantity).to.eql(2);
    pm.expect(item.total).to.eql('10.00');
});
pm.collectionVariables.set('cartItemId', item.id);"""),
    request('Изменить количество на 3', 'PATCH', '/api/cart/items/{{cartItemId}}/',
            token='buyerToken', body={'quantity': 3}, tests=status(200) + """
pm.test('Количество 3', () => pm.expect(pm.response.json().quantity).to.eql(3));"""),
    request('Количество больше остатка (негатив)', 'PATCH', '/api/cart/items/{{cartItemId}}/',
            token='buyerToken', body={'quantity': 999}, tests=status(400) + """
pm.test('Сообщение о нехватке и остаток', () => {
    pm.expect(pm.response.json().detail).to.eql('Недостаточно товара на складе.');
    pm.expect(pm.response.json().stock).to.eql(10);
});"""),
    request('Товар без остатка (негатив)', 'POST', '/api/cart/items/', token='buyerToken',
            body={'product_id': '{{outOfStockId}}'}, tests=status(400) + """
pm.test('Нет в наличии', () => pm.expect(pm.response.json().detail).to.eql('Товара нет в наличии.'));"""),
    request('Количество 0 (негатив)', 'POST', '/api/cart/items/', token='buyerToken',
            body={'product_id': '{{productId}}', 'quantity': 0}, tests=status(400) + """
pm.test('Ошибка поля quantity', () => pm.expect(pm.response.json()).to.have.property('quantity'));"""),
    request('Чужая позиция корзины — IDOR (негатив)', 'PATCH', '/api/cart/items/{{cartItemId}}/',
            token='buyer2Token', body={'quantity': 1}, tests=status(404)),
    request('Содержимое корзины', 'GET', '/api/cart/', token='buyerToken', tests=status(200) + """
const c = pm.response.json();
pm.test('Одна позиция, 3 шт., итог 15.00', () => {
    pm.expect(c.items).to.have.lengthOf(1);
    pm.expect(c.total_items).to.eql(3);
    pm.expect(c.total_cost).to.eql('15.00');
});"""),
]}

orders = {'name': '4. Заказы', 'item': [
    request('Заказ с неверным телефоном (негатив)', 'POST', '/api/orders/', token='buyerToken',
            body={'customer_name': 'Анна', 'customer_phone': 'abc'}, tests=status(400) + """
pm.test('Ошибка поля customer_phone', () => pm.expect(pm.response.json()).to.have.property('customer_phone'));"""),
    request('Оформить заказ с промокодом QA10', 'POST', '/api/orders/', token='buyerToken',
            body={'customer_name': 'Анна Тестова', 'customer_phone': '+375 (29) 123-45-67',
                  'customer_email': 'anna@qa.by', 'promo_code': 'QA10'}, tests=status(201) + """
const o = pm.response.json();
pm.test('Статус paid, дата оплаты заполнена', () => {
    pm.expect(o.status).to.eql('paid');
    pm.expect(o.paid_at).to.be.a('string');
});
pm.test('Сумма 13.50 (15.00 − 10 %)', () => pm.expect(o.total_amount).to.eql('13.50'));
pm.test('Позиция: QA Корм тестовый × 3 по 5.00', () => {
    pm.expect(o.items[0].product_name).to.eql('QA Корм тестовый');
    pm.expect(o.items[0].quantity).to.eql(3);
    pm.expect(o.items[0].price).to.eql('5.00');
});
pm.collectionVariables.set('orderId', o.id);"""),
    request('Корзина после заказа пуста', 'GET', '/api/cart/', token='buyerToken',
            tests=status(200) + """
pm.test('Позиций нет', () => pm.expect(pm.response.json().items).to.be.empty);"""),
    request('Список своих заказов', 'GET', '/api/orders/', token='buyerToken', tests=status(200) + """
pm.test('Есть только что созданный заказ', () => {
    const ids = pm.response.json().map(o => o.id);
    pm.expect(ids).to.include(pm.collectionVariables.get('orderId'));
});"""),
    request('Свой заказ по номеру', 'GET', '/api/orders/{{orderId}}/', token='buyerToken',
            tests=status(200) + """
pm.test('Номер совпадает', () => pm.expect(pm.response.json().id).to.eql(pm.collectionVariables.get('orderId')));"""),
    request('Чужой заказ — IDOR (негатив)', 'GET', '/api/orders/{{orderId}}/', token='buyer2Token',
            tests=status(404)),
    request('Заказ с пустой корзиной (негатив)', 'POST', '/api/orders/', token='buyerToken',
            body={'customer_name': 'Анна', 'customer_phone': '+375 (29) 123-45-67'},
            tests=status(400) + """
pm.test('Корзина пуста', () => pm.expect(pm.response.json().detail).to.eql('Корзина пуста.'));"""),
]}

lifecycle = {'name': '5. Жизненный цикл заказа', 'item': [
    request('Покупатель меняет статус (негатив)', 'PATCH', '/api/orders/{{orderId}}/status/',
            token='buyerToken', body={'status': 'completed'}, tests=status(403)),
    request('Администратор: paid → completed', 'PATCH', '/api/orders/{{orderId}}/status/',
            token='adminToken', body={'status': 'completed'}, tests=status(200) + """
pm.test('Статус completed', () => {
    pm.expect(pm.response.json().status).to.eql('completed');
    pm.expect(pm.response.json().status_display).to.eql('Выполнен');
});"""),
    request('Запрещённый переход completed → pending (негатив)', 'PATCH',
            '/api/orders/{{orderId}}/status/', token='adminToken', body={'status': 'pending'},
            tests=status(400) + """
pm.test('Сообщение о недопустимом переходе', () => pm.expect(pm.response.json().detail).to.include('Недопустимый переход'));"""),
    request('Несуществующий статус (негатив)', 'PATCH', '/api/orders/{{orderId}}/status/',
            token='adminToken', body={'status': 'lost'}, tests=status(400) + """
pm.test('Ошибка поля status', () => pm.expect(pm.response.json()).to.have.property('status'));"""),
]}

stats = {'name': '6. Статистика', 'item': [
    request('Статистика для покупателя (негатив)', 'GET', '/api/statistics/', token='buyerToken',
            tests=status(403)),
    request('Статистика для сотрудника', 'GET', '/api/statistics/', token='staffToken',
            tests=status(200) + """
const s = pm.response.json();
pm.test('Структура отчёта', () => pm.expect(s).to.have.keys('total_revenue', 'sales_count', 'average_check', 'top_products', 'products_by_category'));
pm.test('Топ — не больше 5 товаров', () => pm.expect(s.top_products.length).to.be.at.most(5));"""),
]}

misc = {'name': '7. Прочее', 'item': [
    request('Несуществующая ручка (негатив)', 'GET', '/api/no-such-endpoint/', tests=status(404) + """
pm.test('Ответ в JSON', () => pm.expect(pm.response.json().detail).to.eql('Ресурс API не найден.'));"""),
    request('Выход покупателя', 'POST', '/api/auth/logout/', token='buyerToken', tests=status(204)),
    request('Старый токен после выхода (негатив)', 'GET', '/api/cart/', token='buyerToken',
            tests=status(401)),
]}

collection = {
    'info': {'name': 'ZOOMARKET REST API',
             'description': 'ЛР4: позитивные и негативные проверки всех эндпоинтов вариантов '
                            'использования. Запускать по порядку на базе с QA-данными.',
             'schema': 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json'},
    'item': [auth, catalog, cart, orders, lifecycle, stats, misc],
    'event': [{'listen': 'test', 'script': {'type': 'text/javascript', 'exec': [
        "pm.test('Время ответа < 1000 мс', () => pm.expect(pm.response.responseTime).to.be.below(1000));",
        "if (pm.response.code !== 204) {",
        "  pm.test('Content-Type: application/json', () => pm.response.to.have.header('Content-Type', 'application/json'));",
        "}"]}}],
    'variable': [{'key': k, 'value': ''} for k in
                 ('buyerToken', 'buyer2Token', 'staffToken', 'adminToken', 'productId',
                  'outOfStockId', 'cartItemId', 'orderId')],
}
environment = {'name': 'ZOOMARKET local', 'values': [
    {'key': 'baseUrl', 'value': 'http://127.0.0.1:8002', 'enabled': True}]}

(HERE / 'ZOOMARKET.postman_collection.json').write_text(
    json.dumps(collection, ensure_ascii=False, indent=2), encoding='utf-8')
(HERE / 'ZOOMARKET.local.postman_environment.json').write_text(
    json.dumps(environment, ensure_ascii=False, indent=2), encoding='utf-8')
count = sum(len(f['item']) for f in collection['item'])
print(f'Коллекция собрана: {count} запросов')

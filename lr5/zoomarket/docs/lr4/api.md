# REST API ZOOMARKET

Добавлен в ЛР4: веб-интерфейс сайта отдаёт только HTML, а для тестирования в Postman нужен API с JSON-ответами и входом по токену. API повторяет варианты использования из [требований](../requirements.md) и использует те же модели и бизнес-правила.

- Код: `shop/api/` (`views.py` — обработчики, `serializers.py` — формат данных и проверка ввода, `permissions.py` — права по ролям, `urls.py` — маршруты).
- Библиотека: Django REST Framework 3.18, авторизация `rest_framework.authtoken`.
- Формат: JSON. Авторизация: заголовок `Authorization: Token <ключ>`; ключ выдаёт `POST /api/auth/login/`.
- Автотесты API: `shop/tests/test_api.py` (35 тестов), коллекция Postman: `qa/postman/`.

## Эндпоинты

| Метод и путь | Доступ | Назначение | UC / FR | Коды ответа |
|---|---|---|---|---|
| `POST /api/auth/login/` | все | Вход: `{username, password}` → `{token, user: {id, username, role}}` | UC-04, FR-06 | 200, 400 |
| `POST /api/auth/logout/` | с токеном | Выход: токен удаляется | FR-06 | 204, 401 |
| `GET /api/products/` | все | Каталог; параметры `search`, `category`, `min_price`, `max_price`, `sort=price_asc\|price_desc` | UC-01, FR-01 – FR-03 | 200 |
| `GET /api/products/{id}/` | все | Карточка товара с описанием и одобренными отзывами | UC-02, FR-04 | 200, 404 |
| `GET /api/cart/` | покупатель | Корзина: позиции, количество, итог | UC-05, FR-08 | 200, 401, 403 |
| `POST /api/cart/items/` | покупатель | Добавить товар `{product_id, quantity}` | UC-05, FR-08 | 201, 400, 404 |
| `PATCH /api/cart/items/{id}/` | покупатель (своя позиция) | Изменить количество `{quantity}` | UC-05, FR-08 | 200, 400, 404 |
| `DELETE /api/cart/items/{id}/` | покупатель (своя позиция) | Удалить позицию | UC-05, FR-08 | 204, 404 |
| `POST /api/orders/` | покупатель | Оформить заказ из корзины: `{customer_name, customer_phone, customer_email?, pickup_point_id?, promo_code?, comment?}` | UC-06, UC-07, FR-09 – FR-12 | 201, 400, 403 |
| `GET /api/orders/` | с токеном | Свои заказы | UC-09, FR-14 | 200, 401 |
| `GET /api/orders/{id}/` | владелец, сотрудник, админ | Заказ по номеру; чужой — 404 | FR-13 | 200, 401, 404 |
| `PATCH /api/orders/{id}/status/` | администратор | Сменить статус `{status}` по допустимым переходам | UC-11, FR-17 | 200, 400, 403, 404 |
| `GET /api/statistics/` | сотрудник, админ | Выручка, средний чек, топ-5, товары по категориям | UC-10, FR-16 | 200, 401, 403 |
| любой другой `/api/...` | все | Неизвестный ресурс | — | 404 (JSON) |

## Поведение, отличающееся от веб-интерфейса

API писался заново, поэтому в нём сразу учтены проверки, которых не хватает веб-версии. Эти дефекты остаются открытыми **для веб-интерфейса**:

| Дефект веб-интерфейса | Как в API |
|---|---|
| DEF-01: нехватка остатка → HTTP 500 | 400 «Недостаточно товара на складе», данные не меняются; заказ создаётся в транзакции |
| DEF-06: нет серверной проверки телефона и e-mail | 400 с ошибкой поля `customer_phone` / `customer_email` |
| DEF-07: отмена не возвращает остатки, любые переходы | разрешены только переходы диаграммы состояний; при отмене остатки и использование промокода возвращаются |
| DEF-04: статистика доступна покупателю | 403 для покупателя |
| DEF-05: изменения по GET | изменения только методами POST / PATCH / DELETE |

Правила промокода в API те же, что на сайте (`PromoCode.can_be_used` и скидка от всей суммы), поэтому **DEF-02** проявляется и в API. Поиск использует тот же `icontains`, поэтому **DEF-08** тоже.

## Пример

```http
POST /api/auth/login/
Content-Type: application/json

{"username": "qa_buyer", "password": "QaPass-2026!"}
```
```json
{"token": "4f1c…e9a0", "user": {"id": 31, "username": "qa_buyer", "role": "customer"}}
```
```http
POST /api/orders/
Authorization: Token 4f1c…e9a0
Content-Type: application/json

{"customer_name": "Анна Тестова", "customer_phone": "+375 (29) 123-45-67", "promo_code": "QA10"}
```
```json
{"id": 21, "status": "paid", "status_display": "Оплачен", "total_amount": "13.50",
 "promo_code": "QA10", "items": [{"product_name": "QA Корм тестовый", "price": "5.00", "quantity": 3, "total": "15.00"}],
 "warnings": [], "...": "..."}
```

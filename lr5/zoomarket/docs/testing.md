# Тестирование (ЛР2)

## Запуск

```bash
pip install -r requirements-dev.txt
python -m pytest                                   # все тесты (порядок случайный: pytest-randomly)
python -m pytest -m unit                           # только модульные
python -m pytest -m integration                    # только интеграционные
python -m pytest -m scenario                       # только сценарные
python -m pytest --cov --cov-report=term-missing   # покрытие (настройки в .coveragerc)
```

## Структура

| Файл | Вид | Что проверяет | Зависимости |
|---|---|---|---|
| `shop/tests/test_unit.py` | модульные (91 шт.) | валидатор телефона, `PromoCode.can_be_used`, возраст, суммы корзины/позиции заказа, `Sale.save`, `SaleForm`, возраст при регистрации, роли, `_parse_decimal`, middleware, логика `currency_rates`/`weather`/`calendar_view` | БД не используется; время, `requests`, `render`, `Model.save` заменены `unittest.mock` |
| `shop/tests/test_integration.py` | интеграционные | ограничения и каскады БД, каталог (фильтры/поиск/сортировка), карточка товара, регистрация, кабинеты, статистика, прямая покупка; курсы валют и погода | SQLite (тестовая БД), HTTP-заглушки `responses` на уровне `requests` |
| `shop/tests/test_scenarios.py` | сценарные | цепочки: каталог → корзина → заказ → оплата → подтверждение; `pending → paid → completed/cancelled` через админку; жизненный цикл отзыва; права доступа; негативные сценарии | БД, админка Django |
| `shop/tests/test_api.py` | интеграционные (ЛР4) | REST API: вход по токену, каталог, корзина, заказы, переходы статусов, IDOR, права по ролям | тестовый клиент DRF, БД |
| `shop/tests/test_legacy_smoke.py` | дымовые (из ЛР1) | доступность страниц, базовый CRUD | БД |

Приёмы: структура Arrange–Act–Assert, `@pytest.mark.parametrize` для наборов данных и граничных значений, негативные тесты (невалидный ввод, исключения БД, отказы внешних сервисов, чужие данные), независимые функциональные фикстуры (`conftest.py`), случайный порядок запуска.

Открытые дефекты из `ISSUES.md` закреплены тестами `xfail(strict=True)`: пока дефект есть, тест «ожидаемо падает»; после исправления тест начнёт падать как XPASS и подскажет снять пометку.

## Покрытие

Измерено `pytest-cov` (branch coverage). Из подсчёта исключены миграции, тесты, `settings.py`, `wsgi.py`, `asgi.py`, `manage.py`, `apps.py`, служебные скрипты наполнения БД (`.coveragerc`).

| Модуль | Покрытие |
|---|---|
| `shop/models.py` | 97 % |
| `shop/views.py` | 95 % |
| `shop/forms.py` | 98 % |
| `shop/middleware.py` | 100 % |
| `shop/admin.py` | 99 % |
| **Итого** | **96 %** (требование ≥ 70 %) |

Результат прогона: 274 passed, 11 xfailed (ЛР2). В ЛР4 добавлены `shop/tests/test_api.py` (35 тестов REST API) и UI-тесты `ui_tests/` (см. [lr4/ui-tests.md](lr4/ui-tests.md)); бэкенд-набор ЛР4: **309 passed, 11 xfailed, покрытие 95 %**.

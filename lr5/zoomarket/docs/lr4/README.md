# ЛР4 — вёрстка и совместимость, API в Postman, безопасность, UI-автотесты

| Пункт задания | Документ | Код / инструменты |
|---|---|---|
| 1. Вёрстка и совместимость | [layout/README.md](layout/README.md), таблица [layout/compatibility.md](layout/compatibility.md) | `qa/layout_check.py` |
| 2. API в Postman | [postman/README.md](postman/README.md), описание API — [api.md](api.md) | `shop/api/` (новый REST API), `qa/postman/` (коллекция, окружение, запуск Newman), `shop/tests/test_api.py` |
| 3. Безопасность | [security/README.md](security/README.md), таблица [security/checks.md](security/checks.md) | `qa/security_check.py` |
| 4. UI-автотесты | [ui-tests.md](ui-tests.md) | `ui_tests/` (Playwright, Page Object) |

## Что добавлено в проект

- **REST API** (`shop/api/`): вход по токену, каталог, корзина, заказы, смена статуса, статистика. Нужен для пункта 2: до ЛР4 сайт отдавал только HTML. Зависимость `djangorestframework` добавлена в `requirements.txt`, таблица токенов — миграцией `authtoken`.
- **Переменная `ZOOMARKET_DB`** в `settings.py` (появилась в ЛР3): все скрипты проверок работают на копии базы в `qa/tmp/`, основная `db.sqlite3` не меняется.

## Новые дефекты

Добавлены в [ISSUES.md](../../ISSUES.md):

| ID | Важность | Дефект | Где найден |
|---|---|---|---|
| DEF-09 | Medium | На телефонах таблицы каталога, корзины, статистики шире экрана | вёрстка |
| DEF-10 | Low | Логотип не ведёт на главную | вёрстка |
| DEF-11 | Low | Длинное слово в названии товара ломает карточку и каталог | вёрстка |
| DEF-12 | Low | Пустая кнопка «−» в корзине | вёрстка |
| DEF-13 | Low | Разный формат денежных сумм (точка / запятая) | вёрстка |
| DEF-14 | Medium | `DEBUG` по умолчанию включён: страницы ошибок раскрывают стек, пути, SQL | безопасность |
| DEF-15 | Medium | Вход, оформление заказа, смена статуса не журналируются | безопасность |

Подтверждены ранее найденные DEF-04 (статистика доступна покупателю) и DEF-05 (изменения по GET).

## Статус пунктов, зависящих от окружения

- **Postman:** коллекция выполнена в Postman Runner — **151 из 151 проверки пройдены** ([postman/report.md](postman/report.md)). Экспорт результатов в Postman 12 платный, поэтому отчёт собран из коллекции, подтверждение — скриншот итогов Runner.
- **Браузеры:** проверены Chrome, Edge и Firefox 160 (установленный, через Selenium — `qa/layout_firefox.py`), плюс мобильные эмуляции Pixel 7 и iPhone 13. WebKit из Playwright удалён защитой Windows; реальный Safari на Windows недоступен.

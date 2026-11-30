# UI-автотесты на Playwright (ЛР4, п. 4)

## Структура

```
ui_tests/
├── conftest.py          фикстуры: live_server, фабрики данных, вход, скриншот при падении
├── test_ui_shop.py      10 UI-сценариев
├── pages/               Page Object — по классу на страницу
│   ├── base_page.py     общее: открыть страницу, ждать сообщение, проверить URL
│   ├── login_page.py    форма входа
│   ├── register_page.py форма регистрации
│   ├── catalog_page.py  поиск, сортировка, «В корзину», цены
│   ├── cart_page.py     позиция, количество, «+», переход к оформлению
│   ├── checkout_page.py поля заказа, «Оформить заказ»
│   ├── order_page.py    подтверждение: статус, итог
│   └── reviews_page.py  список отзывов, форма добавления
└── artifacts/           скриншоты упавших тестов (создаётся автоматически)
```

## Тесты

| Тест | Сценарий | FR |
|---|---|---|
| `test_registration_opens_customer_dashboard` | регистрация → личный кабинет, сообщение «Регистрация успешна» | FR-05 |
| `test_login_with_wrong_password_shows_error` | неверный пароль → ошибка, остаёмся на странице входа | FR-06 |
| `test_guest_is_sent_to_login_from_cart` | гость на `/cart/` → вход с `next=/cart/` | FR-07 |
| `test_catalog_search_and_sort_by_price_desc` | поиск «Корм» + сортировка по убыванию цены | FR-03 |
| `test_add_to_cart_and_increase_quantity` | «В корзину» → «+» → количество 2, итог 10,00 | FR-08 |
| `test_quantity_cannot_exceed_stock` | «+» при остатке 1 → сообщение, количество 1 | FR-08 |
| `test_full_purchase_with_promo_code` | каталог → корзина → оформление с промокодом → подтверждение «Оплачен», 9,00 BYN, остаток уменьшился | FR-11, FR-12, FR-13 |
| `test_checkout_with_empty_phone_is_blocked` | пустой телефон → браузер не отправляет форму, заказа нет | FR-09 |
| `test_new_review_is_hidden_until_moderation` | отзыв → сообщение о модерации, в списке его нет | FR-15 |
| `test_customer_cannot_open_statistics` | `xfail`: покупатель открывает статистику (DEF-04) | FR-16 |

## Как выполнены рекомендации задания

| Рекомендация | Реализация |
|---|---|
| Паттерн Page Object | тесты не содержат селекторов: все локаторы и действия — в классах `ui_tests/pages/` (например, `CatalogPage.add_to_cart(article)`, `CheckoutPage.place_order(...)`) |
| Свои тестовые данные, независимость | сайт поднимается фикстурой `live_server` на чистой тестовой БД, которая очищается после каждого теста; данные создают фабрики `make_customer`, `make_product`, `make_promo`, `pickup_point` с уникальными логинами и артикулами |
| Явные ожидания вместо пауз | только `expect(...)` Playwright (`to_have_url`, `to_have_text`, `to_be_visible`, `to_contain_text`) и `wait_for_url`; `time.sleep` не используется |
| Скриншот при падении | хук `pytest_runtest_makereport` в `conftest.py`: если тест упал (или ожидаемо упал — `xfail`), сохраняется полный скриншот страницы в `ui_tests/artifacts/<имя теста>.png` |

## Запуск

```bat
venv\Scripts\activate.bat
python -m pytest ui_tests                            :: встроенный Chromium
python -m pytest ui_tests --browser-channel chrome   :: Google Chrome
python -m pytest ui_tests --browser-channel msedge   :: Microsoft Edge
python -m pytest ui_tests --headed --slowmo 300      :: с видимым окном браузера
```

Результат: **9 passed, 1 xfailed** в Chromium, Chrome и Edge. Скриншот ожидаемого падения: `ui_tests/artifacts/test_customer_cannot_open_statistics_chromium_.png`.

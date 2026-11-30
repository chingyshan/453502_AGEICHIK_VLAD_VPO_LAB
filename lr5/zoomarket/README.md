# ZOOMARKET — веб-приложение зоомагазина

## 1. Название, назначение, пользователи

**ZOOMARKET** — интернет-витрина и система учёта небольшого зоомагазина (г. Минск). Приложение решает две задачи:

1. **Витрина для покупателей:** каталог товаров с поиском и фильтрами, корзина, оформление заказа с самовывозом и промокодами, отзывы, новости, FAQ, контакты, вакансии.
2. **Учёт для сотрудников:** товары и остатки, поставщики и поставки, продажи, промокоды, пункты самовывоза, модерация отзывов, статистика продаж.

| Целевая группа | Что делает в системе |
|---|---|
| Гость (аноним) | Смотрит каталог, новости, FAQ, контакты, вакансии, промокоды; регистрируется |
| Покупатель | Формирует корзину, оформляет заказ, пишет отзывы, смотрит личный кабинет |
| Сотрудник | Смотрит личный кабинет (поставщики, продажи, поставки), статистику |
| Администратор | Управляет всеми данными через `/admin/`, модерирует отзывы, меняет статусы заказов |

## 2. Стек технологий

| Слой | Технология |
|---|---|
| Язык | Python 3.13 (образ `python:3.13-slim`) |
| Веб-фреймворк | Django `>=5.0,<6.1` (шаблоны Django, ORM, встроенная админка, `django.contrib.auth`) |
| СУБД | SQLite 3 (файл `db.sqlite3`) |
| Графики | matplotlib (бэкенд `Agg`, картинки отдаются в base64) |
| REST API | Django REST Framework 3.18, авторизация по токену (ЛР4, [docs/lr4/api.md](docs/lr4/api.md)) |
| HTTP-клиент | requests (курсы валют, погода) |
| Работа с изображениями | Pillow (`ImageField`) |
| Инструменты | django-extensions + pydotplus (диаграмма моделей `models_diagram.dot`), coverage |
| Прод-сервер | gunicorn (`render.yml`) |
| Контейнеризация / деплой | Dockerfile, docker-compose.yml, render.yml (Render.com) |
| Фронтенд | серверные HTML-шаблоны, CSS внутри `base.html`, JavaScript не используется |

## 3. Архитектура

Классическое монолитное MVT-приложение Django: один проект `zoomarket` (конфигурация) и одно приложение `shop` (вся предметная логика).

```mermaid
flowchart LR
    U["Браузер<br/>(гость / покупатель / сотрудник / админ)"]

    subgraph DJ["Django-проект zoomarket"]
        direction TB
        MW["Middleware<br/>Session, CSRF, Auth,<br/>LoginRedirectMiddleware"]
        URL["urls.py<br/>zoomarket/urls.py → shop/urls.py"]
        V["views.py<br/>функции-представления"]
        F["forms.py<br/>ReviewForm, SaleForm,<br/>CustomerRegistrationForm"]
        M["models.py<br/>ORM-модели"]
        T["templates/shop/*.html<br/>шаблоны"]
        A["admin.py<br/>Django Admin"]
        MW --> URL --> V
        V --> F
        V --> M
        V --> T
        A --> M
    end

    DB[("SQLite<br/>db.sqlite3")]
    FS[["Файловая система<br/>media/ (картинки)<br/>shop.log (журнал)"]]
    NB["API НБ РБ<br/>api.nbrb.by"]
    OM["API Open-Meteo<br/>api.open-meteo.com"]

    U -- "HTTP" --> MW
    T -- "HTML" --> U
    U -- "/admin/" --> A
    M -- "SQL" --> DB
    M -- "ImageField" --> FS
    V -- "logging" --> FS
    V -- "requests.get" --> NB
    V -- "requests.get" --> OM
```

Поток запроса: браузер → middleware (сессия, CSRF, аутентификация) → маршрутизатор `urls.py` → функция-представление `views.py` → (форма / ORM-модель → SQLite) → шаблон → HTML-ответ.

## 4. Модули

### Конфигурация проекта (`zoomarket/`)

| Файл | Ответственность |
|---|---|
| `settings.py` | Настройки: приложения, middleware, SQLite, медиа, логирование (файл `shop.log` + консоль), URL входа/выхода; `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` читаются из переменных окружения |
| `urls.py` | Корневая маршрутизация: `/admin/` и включение `shop.urls`; раздача `media/` при `DEBUG=True` |
| `wsgi.py`, `asgi.py` | Точки входа WSGI/ASGI-серверов |

### Приложение `shop/`

| Модуль | Ответственность |
|---|---|
| `models.py` | Модели данных. Каталог: `Category`, `Product`, `Supplier`, `Supply`. Люди: `Employee`, `Customer` (оба связаны 1:1 со стандартным `User`). Продажи: `Cart`, `CartItem`, `Order`, `OrderItem`, `Sale`, `PromoCode`, `PickupPoint`. Контент: `Review`, `Article`, `GlossaryTerm`, `Contact`, `Vacancy`, `CompanyInfo`, `CompanyHistory`, `Partner`, `Banner` |
| `views.py` | Бизнес-логика: каталог и фильтры, карточка товара, регистрация, корзина, оформление заказа и промокоды, отзывы (CRUD), личные кабинеты, статистика с графиками, курсы валют, погода, календарь, информационные страницы |
| `forms.py` | Формы и валидация: `CustomerRegistrationForm` (телефон `+375 (XX) XXX-XX-XX`, код 25/29/33/44; единый валидатор `phone_validator` в `models.py`, возраст ≥ 18), `ReviewForm`, `SaleForm` (1 ≤ количество ≤ остатка) |
| `middleware.py` | `LoginRedirectMiddleware`: перенаправляет `/accounts/profile/` в кабинет по роли пользователя |
| `urls.py` | Маршруты приложения (каталог, корзина, заказ, отзывы, кабинеты, API-страницы и т. д.) |
| `admin.py` | Настройка админки: инлайны, фильтры и поиск по всем моделям, управление заказами |
| `templates/shop/` | 26 HTML-шаблонов; общий каркас `base.html` |
| `migrations/` | Миграции схемы БД (`0001`–`0004`) |
| `tests/` | Пакет тестов (pytest): модульные, интеграционные, сценарные, дымовые — см. [docs/testing.md](docs/testing.md) |

### Вспомогательные файлы в корне

| Файл | Назначение |
|---|---|
| `fill_test_data.py` | Заполнение БД тестовыми данными. **Предварительно удаляет существующие данные таблиц** |
| `add_10.py`, `add_default_images.py` | Дозаполнение сотрудников/клиентов и картинок-заглушек |
| `models_diagram.dot` | Диаграмма моделей (генерируется django-extensions) |
| `Dockerfile`, `docker-compose.yml`, `render.yml` | Контейнер и деплой |
| `docs/` | Документация: [спецификация требований](docs/requirements.md), [жизненный цикл заказа](docs/order-lifecycle.md) |
| `ISSUES.md` | Реестр дефектов, найденных при верификации |

## 5. Точки интеграции

| Точка | Как используется | Где в коде |
|---|---|---|
| **БД SQLite** | Единственное хранилище данных, файл `db.sqlite3` в корне проекта | `settings.DATABASES` |
| **Файловая система: `media/`** | Загружаемые изображения (товары, статьи, баннеры, партнёры, контакты, логотип) | `ImageField`, `MEDIA_ROOT` |
| **Файловая система: `shop.log`** | Журнал приложения (уровень INFO для `django`, DEBUG для `shop`) | `settings.LOGGING` |
| **API Национального банка РБ** | `GET https://api.nbrb.by/exrates/rates?periodicity=0` — курсы USD, EUR, RUB; ключ не нужен | `views.currency_rates` |
| **API Open-Meteo** | `GET https://api.open-meteo.com/v1/forecast` — текущая погода для 5 городов; ключ не нужен | `views.weather` |
| **Django Admin** | Веб-интерфейс управления данными, `/admin/` | `admin.py` |

Эл. почта, платёжные системы и другие внешние сервисы **не подключены**: «оплата» заказа — имитация.

## 6. Сборка и запуск

### Локально

```bash
# 1. Зависимости (Python 3.12+, в Docker используется 3.13)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. База данных
python manage.py migrate

# 3. (необязательно) тестовые данные — ВНИМАНИЕ: скрипт очищает таблицы
python fill_test_data.py

# 4. Администратор (если его нет в БД)
python manage.py createsuperuser

# 5. Запуск
python manage.py runserver
```

Сайт: <http://127.0.0.1:8000/>, админка: <http://127.0.0.1:8000/admin/>.
Репозиторий уже содержит заполненную `db.sqlite3`, поэтому шаги 2–4 можно пропустить.

### Тесты и покрытие

```bash
pip install -r requirements-dev.txt
python -m pytest                                   # 309 passed, 11 xfailed (с тестами API)
python -m pytest ui_tests                          # UI-тесты Playwright (ЛР4)
python -m pytest --cov --cov-report=term-missing   # покрытие 96 %
```

Подробности — в [docs/testing.md](docs/testing.md).

### Docker

```bash
docker compose up --build        # приложение на http://localhost:8000
```

> Контейнер запускает `runserver` и не выполняет `migrate`; для чистой БД выполните
> `docker compose exec web python manage.py migrate`.

### Деплой на Render

`render.yml` описывает веб-сервис: сборка `pip install -r requirements.txt && migrate && collectstatic`, запуск `gunicorn zoomarket.wsgi:application`.
Шаг `collectstatic` проходит: `SECRET_KEY`, `DEBUG` и `ALLOWED_HOSTS` берутся из переменных окружения, заданных в `render.yml`.

## 7. Основные URL

| URL | Назначение | Доступ |
|---|---|---|
| `/`, `/about/`, `/news/`, `/faq/`, `/contacts/`, `/vacancies/`, `/promo/`, `/privacy/` | Информационные страницы | все |
| `/catalog/`, `/product/<id>/` | Каталог и карточка товара | все |
| `/accounts/register/`, `/accounts/login/`, `/accounts/logout/` | Регистрация, вход, выход | все |
| `/cart/`, `/checkout/`, `/order/<id>/confirmation/` | Корзина и заказ | авторизованные |
| `/reviews/`, `/reviews/add/` | Отзывы | чтение — все, запись — авторизованные |
| `/customer/dashboard/`, `/employee/dashboard/` | Личные кабинеты | покупатель / активный сотрудник |
| `/statistics/` | Статистика и графики | авторизованные (должна быть только для сотрудников, см. DEF-04) |
| `/currency/`, `/weather/`, `/calendar/` | Внешние данные и календарь | все |
| `/admin/` | Администрирование | персонал |
| `/api/...` | REST API: вход, каталог, корзина, заказы, статусы, статистика | по токену, см. [docs/lr4/api.md](docs/lr4/api.md) |

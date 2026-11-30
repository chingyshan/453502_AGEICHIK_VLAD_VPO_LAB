# ЛР3 — план тестирования, чек-лист, тест-кейсы, выполнение, дефекты

| Пункт задания | Документ |
|---|---|
| 1. План тестирования | [test-plan.md](test-plan.md) |
| 2. Чек-лист по всем FR | [checklist.md](checklist.md) |
| 3. Тест-кейсы (33 шт.) | [test-cases.md](test-cases.md) |
| 4. Выполнение, статусы, скриншоты | [test-execution.md](test-execution.md), папка [screenshots/](screenshots/) |
| 5. Описание дефектов | [defect-reports.md](defect-reports.md) |

## Как повторить прогон

```bat
venv\Scripts\activate.bat
python qa\run_test_cases.py
```

Скрипт копирует `db.sqlite3` в `qa\tmp\qa.sqlite3`, создаёт QA-данные (`qa\seed_test_data.py`), запускает сервер на порту 8001 и по шагам выполняет каждый тест-кейс в браузере Chromium. Скриншоты и оба документа (`test-cases.md`, `test-execution.md`) формируются заново. Основная база `db.sqlite3` не меняется.

Тест-кейсы можно пройти и вручную: открыть сайт на копии базы с QA-данными и выполнить шаги из `test-cases.md`. Логины QA-пользователей: `qa_buyer`, `qa_buyer2`, `qa_regular`, `qa_staff`, `qa_admin`, пароль `QaPass-2026!`.

## Итог

33 тест-кейса выполнены (100 %), пройдено 25 (76 %), не пройдено 8. Все падения соответствуют дефектам из [ISSUES.md](../../ISSUES.md): DEF-01, DEF-02 (2 кейса), DEF-03, DEF-04, DEF-06, DEF-07, DEF-08.

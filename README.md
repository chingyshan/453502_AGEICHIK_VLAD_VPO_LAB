# Верификация программного обеспечения — лабораторные работы 3–5

Агейчик Влад, группа 453502. Проект — веб-приложение зоомагазина ZOOMARKET (Django, SQLite).

| Папка | Лабораторная |
|---|---|
| `lr3/` | План тестирования, чек-лист, тест-кейсы, выполнение, отчёты о дефектах — `zoomarket/docs/lr3/` |
| `lr4/` | Вёрстка и совместимость, REST API и Postman, безопасность, UI-автотесты — `zoomarket/docs/lr4/` |
| `lr5/` | Нагрузочное тестирование, линтер, матрица трассируемости — `zoomarket/docs/lr5/` |

Каждая папка — полная копия проекта на момент сдачи лабораторной. Запуск:

```bat
cd lr5\zoomarket
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py runserver
```

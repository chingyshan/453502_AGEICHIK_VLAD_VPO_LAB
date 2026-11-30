"""Запуск Postman-коллекции через Newman с формированием отчёта (ЛР4).

Требуется Node.js и Newman:
    npm install -g newman newman-reporter-htmlextra

Запуск (из корня проекта):
    venv\\Scripts\\python.exe qa\\postman\\run_newman.py           — стенд + Newman + отчёты
    venv\\Scripts\\python.exe qa\\postman\\run_newman.py --serve   — только стенд для Postman
                                                              Runner (остановка — Ctrl+C)

Скрипт копирует db.sqlite3 в qa/tmp/postman.sqlite3, создаёт QA-данные, поднимает сервер на
порту 8002, запускает коллекцию и сохраняет отчёты в docs/lr4/postman/:
report.html (htmlextra), junit.xml, run.json. Основная база не изменяется.
"""
import contextlib
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
TMP = BASE / 'qa' / 'tmp'
OUT = BASE / 'docs' / 'lr4' / 'postman'
NEWMAN = os.environ.get('NEWMAN', 'newman')


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    db = TMP / 'postman.sqlite3'
    shutil.copy(BASE / 'db.sqlite3', db)
    env = dict(os.environ, ZOOMARKET_DB=str(db))
    py = sys.executable
    subprocess.run([py, 'manage.py', 'migrate', '--noinput'], cwd=BASE, env=env, check=True,
                   capture_output=True)
    subprocess.run([py, 'qa/seed_test_data.py'], cwd=BASE, env=env, check=True)
    subprocess.run([py, str(HERE / 'build_collection.py')], check=True)
    server = subprocess.Popen([py, 'manage.py', 'runserver', '127.0.0.1:8002', '--noreload'],
                              cwd=BASE, env=env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
    try:
        if '--serve' in sys.argv:
            print('Стенд запущен: http://127.0.0.1:8002 (QA-данные созданы). Остановка — Ctrl+C.')
            with contextlib.suppress(KeyboardInterrupt):
                server.wait()
            return
        for _ in range(60):
            try:
                urllib.request.urlopen('http://127.0.0.1:8002/api/products/', timeout=1)
                break
            except Exception:
                time.sleep(0.5)
        code = subprocess.call(
            [NEWMAN, 'run', str(HERE / 'ZOOMARKET.postman_collection.json'),
             '-e', str(HERE / 'ZOOMARKET.local.postman_environment.json'),
             '--reporters', 'cli,htmlextra,junit,json',
             '--reporter-htmlextra-export', str(OUT / 'report.html'),
             '--reporter-htmlextra-title', 'ZOOMARKET REST API — отчёт Newman',
             '--reporter-junit-export', str(OUT / 'junit.xml'),
             '--reporter-json-export', str(OUT / 'run.json')],
            shell=os.name == 'nt')
    finally:
        server.terminate()
    sys.exit(code)


if __name__ == '__main__':
    main()

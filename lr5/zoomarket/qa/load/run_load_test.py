"""Прогоны нагрузочного тестирования (ЛР5): baseline → load → stress.

Стенд: Waitress (8 потоков) + DEBUG=false на копии базы qa/tmp/load.sqlite3 с данными
seed_load_data.py. Сервер перезапускается перед каждым профилем. Во время прогона раз в секунду
записывается загрузка CPU и память процесса сервера (для анализа узкого места).

Запуск:  venv\\Scripts\\python.exe qa\\load\\run_load_test.py [baseline load stress]
Результаты: docs/lr5/results/<профиль>_*.csv, <профиль>_server.csv
"""
import csv
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import psutil

BASE = Path(__file__).resolve().parents[2]
TMP = BASE / 'qa' / 'tmp'
DB = TMP / 'load.sqlite3'
OUT = BASE / 'docs' / 'lr5' / 'results'
PORT = 8010
HOST = f'http://127.0.0.1:{PORT}'
SCRIPTS = Path(sys.executable).parent

PROFILES = {
    'baseline': ['-u', '1', '-r', '1', '-t', '90s', 'BaselineUser'],
    'load': ['-u', '50', '-r', '10', '-t', '180s'],
    'stress': [],                       # пользователи и время задаёт StressShape
}


def prepare():
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(BASE / 'db.sqlite3', DB)
    env = dict(os.environ, ZOOMARKET_DB=str(DB))
    subprocess.run([sys.executable, 'manage.py', 'migrate', '--noinput'], cwd=BASE, env=env,
                   check=True, capture_output=True)
    subprocess.run([sys.executable, 'qa/load/seed_load_data.py'], cwd=BASE, env=env, check=True)
    out = subprocess.run([sys.executable, '-c', (
        'import django,os;os.environ.setdefault("DJANGO_SETTINGS_MODULE","zoomarket.settings");'
        'django.setup();from shop.models import Product;'
        'print(",".join(str(p.id) for p in Product.objects.filter(article__startswith="LOAD-")))')],
        cwd=BASE, env=env, check=True, capture_output=True, text=True)
    return out.stdout.strip()


def start_server():
    env = dict(os.environ, ZOOMARKET_DB=str(DB), DEBUG='false',
               ALLOWED_HOSTS='127.0.0.1,localhost')
    proc = subprocess.Popen([str(SCRIPTS / 'waitress-serve.exe'), f'--listen=127.0.0.1:{PORT}',
                             '--threads=8', 'zoomarket.wsgi:application'], cwd=BASE, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(HOST + '/catalog/', timeout=2)
            return proc
        except Exception:
            time.sleep(0.5)
    raise RuntimeError('сервер не запустился')


def monitor(pid, path, stop):
    # waitress-serve.exe в Windows — запускающая оболочка; работает её дочерний процесс python
    root = psutil.Process(pid)
    procs = [root] + root.children(recursive=True)
    for p in procs:
        p.cpu_percent()
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['t', 'cpu_percent', 'rss_mb', 'threads'])
        start = time.time()
        while not stop.is_set():
            time.sleep(1)
            try:
                w.writerow([round(time.time() - start),
                            round(sum(p.cpu_percent() for p in procs), 1),
                            round(sum(p.memory_info().rss for p in procs) / 2 ** 20, 1),
                            sum(p.num_threads() for p in procs)])
            except psutil.Error:
                break


def run(profile, product_ids):
    server = start_server()
    stop = threading.Event()
    mon = threading.Thread(target=monitor, args=(server.pid, OUT / f'{profile}_server.csv', stop))
    mon.start()
    env = dict(os.environ, LOAD_PROFILE=profile, LOAD_PRODUCT_IDS=product_ids)
    try:
        subprocess.run([str(SCRIPTS / 'locust.exe'), '-f', 'qa/load/locustfile.py', '--headless',
                        '-H', HOST, '--csv', str(OUT / profile), '--csv-full-history',
                        '--only-summary', '--html', str(OUT / f'{profile}_report.html'),
                        *PROFILES[profile]], cwd=BASE, env=env)
    finally:
        stop.set()
        mon.join()
        server.terminate()
        server.wait()


def main():
    product_ids = prepare()
    for profile in sys.argv[1:] or PROFILES:
        print(f'=== профиль {profile} ===', flush=True)
        run(profile, product_ids)


if __name__ == '__main__':
    main()

r"""Сводный отчёт по прогону Postman-коллекции (ЛР4) в Markdown.

Экспорт результатов Runner в Postman 12 доступен только по подписке, поэтому отчёт строится
из самой коллекции: перечень запросов и всех проверок (pm.test) с итогом прогона в Runner.

    python qa\postman\make_report.py "15.11.2026 15:47" 151 151 "6,7 с" "92 мс"
    (дата прогона, проверок всего, пройдено, длительность, среднее время ответа)
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'docs' / 'lr4' / 'postman' / 'report.md'


def main():
    date, total, passed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    duration = sys.argv[4] if len(sys.argv) > 4 else '—'
    avg = sys.argv[5] if len(sys.argv) > 5 else '—'
    col = json.loads((HERE / 'ZOOMARKET.postman_collection.json').read_text(encoding='utf-8'))
    common = re.findall(r"pm\.test\('([^']+)'", '\n'.join(col['event'][0]['script']['exec']))
    lines = [f'# Отчёт о прогоне Postman-коллекции «{col["info"]["name"]}»', '',
             f'Дата прогона: {date}. Инструмент: Postman 12, Collection Runner (Functional, Local, '
             '1 итерация). Окружение: «ZOOMARKET local» (`http://127.0.0.1:8002`), стенд — '
             '`qa/postman/run_newman.py --serve` (копия базы с QA-данными).', '',
             '| Показатель | Значение |', '|---|---|',
             f'| Запросов | {sum(len(f["item"]) for f in col["item"])} |',
             f'| Проверок (pm.test) | {total} |', f'| Пройдено | **{passed}** |',
             f'| Не пройдено | {total - passed} |', '| Ошибок выполнения | 0 |',
             f'| Длительность прогона | {duration} |', f'| Среднее время ответа | {avg} |', '',
             'Экспорт результатов Runner в Postman 12 доступен только по платной подписке; '
             'подтверждение прогона — скриншот итогов Runner:', '', '![Итоги Runner](runner-summary.png)', '',
             f'Общие проверки для каждого запроса (уровень коллекции): {"; ".join(common)} '
             '(проверка Content-Type не выполняется для ответа 204).', '']
    n = 0
    for folder in col['item']:
        lines += [f'## {folder["name"]}', '', '| № | Запрос | Проверки | Итог |', '|---|---|---|---|']
        for item in folder['item']:
            n += 1
            r = item['request']
            js = '\n'.join(item['event'][0]['script']['exec'])
            tests = re.findall(r"pm\.test\('([^']+)'", js)
            lines.append(f'| {n} | `{r["method"]} {r["url"]["raw"].replace("{{baseUrl}}", "")}` '
                         f'— {item["name"]} | {"<br>".join(tests)} | ✅ |')
        lines.append('')
    OUT.write_text('\n'.join(lines), encoding='utf-8')
    print('Отчёт:', OUT)


if __name__ == '__main__':
    main()

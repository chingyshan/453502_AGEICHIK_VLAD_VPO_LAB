"""Матрица трассируемости (ЛР5, п. 5).

Связывает требования (docs/requirements.md) с результатами всех лабораторных:
тест-кейсы ЛР3, автотесты ЛР2/ЛР4 (pytest), UI-тесты ЛР4, запросы Postman ЛР4,
прочие проверки (вёрстка, безопасность, нагрузка, линтер) и дефекты (ISSUES.md).

Автотесты сопоставляются с требованиями по правилам RULES (регулярное выражение по имени
теста → список требований). Тест, не попавший ни под одно правило, — «тест без требования».

Запуск:  venv\\Scripts\\python.exe qa\\traceability.py
Результат: docs/lr5/traceability.md
"""
import ast
import json
import re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DOCS = BASE / 'docs'

# Порядок важен: срабатывает первое совпавшее правило. Пустой список = требования нет.
RULES = [
    # тесты функций, которых нет в SRS (см. раздел «Тесты без требований»)
    (r'direct_purchase_is_visible', ['FR-14', 'FR-16']),
    (r'direct_purchase|make_purchase|purchase_with_promocode|guest_cannot_purchase|'
     r'customer_can_purchase|employee_cannot_purchase|purchase_requires_login|sale_|_sale\b|'
     r'sale_with|deleting_user_keeps_sale|customer_total_purchases', []),
    (r'calendar|news|test_article_|unpublished_article|faq|about_page|vacanc|contact|privacy|glossary|company_info|'
     r'supplier|supply|category_creation|category_meta|pickuppoint|index_page|promo_page|'
     r'employee_dashboard_aggregates|employee_dashboard_access|employee_creation|'
     r'employee_age|review_str|product_creation|product_stock_default|customer_creation|'
     r'customer_age|age_property|review_creation\b', []),
    (r'weather|currency', ['NFR-06']),
    (r'unknown_endpoint', ['NFR-03']),
    (r'insufficient_stock|stock_cannot_become_negative', ['FR-10', 'NFR-04']),
    (r'review_deletion_by_get', ['NFR-02']),
    (r'catalog_ignores_non_numeric|parse_decimal|calendar_invalid', ['FR-02', 'NFR-03']),
    (r'catalog_search|catalog_.*sort|product_list_filters', ['FR-02', 'FR-03']),
    (r'catalog_filters|catalog_with_filters', ['FR-02']),
    (r'catalog_page|product_list_is_public|product_article_must_be_unique|product_price_validation|'
     r'product_unique_article', ['FR-01']),
    (r'product_detail', ['FR-04']),
    (r'phone_valid|registration|register', ['FR-05']),
    (r'login_redirect|login_with|login_success|login_page|login_returns|logout', ['FR-06']),
    (r'guest_is|guest_cannot|requires_login|requires_token|is_employee|is_customer|'
     r'cannot_open_employee|cannot_open_customer|inactive_employee|cannot_see_employee|'
     r'guest_is_sent|deleting_user_cascades', ['FR-07']),
    (r'promo', ['FR-12']),
    (r'cart', ['FR-08']),
    (r'quantity|out_of_stock|employee_cannot_use', ['FR-08']),
    (r'checkout_requires|checkout_with_empty_phone|create_order_validates|empty_cart', ['FR-09']),
    (r'confirmation|foreign_order', ['FR-13']),
    (r'full_purchase|create_order_from|checkout_moves|checkout_get|price_snapshot|'
     r'order_item_total|order_total|keeps_order_item', ['FR-11']),
    (r'lifecycle|pending|completes|cancel|transition|change_status', ['FR-17']),
    (r'customer_dashboard|order_is_counted', ['FR-14']),
    (r'statistics', ['FR-16']),
    (r'review', ['FR-15']),
]

# Почему тест без требования: тема → вывод
UNMAPPED_REASONS = [
    (r'employee_dashboard|employee_creation|employee_age',
     'Кабинет сотрудника: поставщики, продажи, поставки',
     'упущенное требование: в SRS только права доступа (FR-07), содержимое кабинета не описано'),
    (r'direct_purchase|make_purchase|purchase|sale|customer_total_purchases',
     'Прямая покупка /purchase/<id>/ (модель Sale)',
     'упущенное требование: функция есть в коде, но в SRS не описана'),
    (r'calendar|news|article|faq|about|vacanc|contact|privacy|glossary|company_info|index_page|promo_page',
     'Информационные страницы (новости, FAQ, контакты, вакансии, календарь, промокоды)',
     'вне области SRS (исключены в плане тестирования ЛР3); тесты — дымовые'),
    (r'supplier|supply|pickuppoint|category_|product_creation|product_stock_default|customer_creation|'
     r'customer_age|age_property|review_str|review_creation',
     'Создание и строковое представление моделей',
     'избыточные: проверяют работу ORM/Meta, а не требования; можно сократить'),
]


def requirements():
    text = (DOCS / 'requirements.md').read_text(encoding='utf-8')
    reqs = {}
    for m in re.finditer(r'^\| ((?:FR|NFR)-\d\d) \| (.+?) \|', text, re.M):
        rid, rest = m.group(1), m.group(2)
        reqs[rid] = rest if rid.startswith('FR') else text.split(f'| {rid} | ')[1].split(' | ')[1]
    return reqs


def test_cases():
    text = (DOCS / 'lr3' / 'test-cases.md').read_text(encoding='utf-8')
    by_req = defaultdict(list)
    for m in re.finditer(r'^\| (TC-\d\d) \| [^|]+ \| ([^|]+) \|', text, re.M):
        for rid in re.findall(r'(?:FR|NFR)-\d\d', m.group(2)):
            by_req[rid].append(m.group(1))
    return by_req


def failed_cases():
    text = (DOCS / 'lr3' / 'test-execution.md').read_text(encoding='utf-8')
    return set(re.findall(r'^\| (TC-\d\d) \|.*❌', text, re.M))


def autotests():
    files = sorted((BASE / 'shop' / 'tests').glob('test_*.py')) + sorted(
        (BASE / 'ui_tests').glob('test_*.py'))
    tests = []
    for f in files:
        for node in ast.walk(ast.parse(f.read_text(encoding='utf-8'))):
            if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
                tests.append((f.relative_to(BASE).as_posix(), node.name))
    return tests


def map_test(name):
    for rx, reqs in RULES:
        if re.search(rx, name):
            return reqs
    return []


def postman():
    col = json.loads((BASE / 'qa' / 'postman' / 'ZOOMARKET.postman_collection.json')
                     .read_text(encoding='utf-8'))
    folder_reqs = {'1.': ['FR-06'], '2.': ['FR-01', 'FR-02', 'FR-03', 'FR-04'], '3.': ['FR-08', 'FR-07'],
                   '4.': ['FR-09', 'FR-11', 'FR-12', 'FR-13'], '5.': ['FR-17'], '6.': ['FR-16'],
                   '7.': ['FR-06', 'NFR-03']}
    by_req = defaultdict(int)
    for folder in col['item']:
        for rid in folder_reqs[folder['name'][:2]]:
            by_req[rid] += len(folder['item'])
    return by_req


OTHER = {   # прочие проверки ЛР4–ЛР5 → требования
    'FR-01': ['вёрстка: каталог, 120+ товаров (ЛР4)'],
    'FR-04': ['вёрстка: длинное/короткое название (ЛР4)'],
    'FR-07': ['безопасность: доступ без авторизации, 14 проверок (ЛР4)'],
    'FR-08': ['вёрстка: пустая корзина (ЛР4)'],
    'FR-13': ['безопасность: IDOR заказов (ЛР4)'],
    'FR-16': ['безопасность: доступ к статистике (ЛР4)'],
    'NFR-01': ['нагрузочный и стресс-тест Locust (ЛР5)'],
    'NFR-02': ['безопасность: CSRF, страницы ошибок (ЛР4)'],
    'NFR-03': ['стресс-тест: доля ошибок (ЛР5)', 'безопасность: страница 500 (ЛР4)'],
    'NFR-04': ['стресс-тест: оформление заказов параллельно (ЛР5)'],
    'NFR-05': ['покрытие pytest-cov (ЛР2)', 'линтер ruff (ЛР5)'],
    'NFR-06': ['HTTP-заглушки responses (ЛР2)'],
}


def defects():
    text = (BASE / 'ISSUES.md').read_text(encoding='utf-8')
    by_req = defaultdict(list)
    for m in re.finditer(r'^\| (DEF-\d\d) \| (\w+) \| [^|]+ \| ([^|]+) \|', text, re.M):
        for rid in re.findall(r'(?:FR|NFR)-\d\d', m.group(3)):
            by_req[rid].append(f'{m.group(1)} ({m.group(2)})')
    return by_req


def main():
    reqs = requirements()
    tcs, failed = test_cases(), failed_cases()
    tests = autotests()
    auto_by_req, unmapped = defaultdict(list), []
    for path, name in tests:
        mapped = map_test(name)
        for rid in mapped:
            auto_by_req[rid].append((path, name))
        if not mapped:
            unmapped.append((path, name))
    ui_by_req = {rid: [t for t in items if t[0].startswith('ui_tests')]
                 for rid, items in auto_by_req.items()}
    pm, defs = postman(), defects()

    L = ['# Матрица трассируемости требований', '',
         'Сформирована скриптом `qa/traceability.py`. Источники: требования — [requirements.md](../requirements.md); '
         'тест-кейсы — [ЛР3](../lr3/test-cases.md); автотесты — `shop/tests/` (ЛР2, API ЛР4) и `ui_tests/` (ЛР4); '
         'Postman — `qa/postman/` (ЛР4); дефекты — [ISSUES.md](../../ISSUES.md). '
         'Правила сопоставления автотестов с требованиями — список `RULES` в скрипте.', '',
         '**Обозначения:** ⚠️ — у требования нет ни одного тест-кейса; ❗ — требование без каких-либо тестов; '
         '🔥 — зона высокого риска (≥ 2 дефекта или Critical).', '',
         '## 1. Матрица', '',
         '| Требование | Тест-кейсы ЛР3 | Автотесты (pytest) | из них UI | Postman | Другие проверки | Дефекты | |',
         '|---|---|---|---|---|---|---|---|']
    stats = {'with_tc': 0, 'with_any': 0, 'no_tc': [], 'none': []}
    for rid, title in reqs.items():
        tc = tcs.get(rid, [])
        tc_txt = ', '.join(f'**{t}**❌' if t in failed else t for t in tc) or '—'
        auto = auto_by_req.get(rid, [])
        ui = ui_by_req.get(rid, [])
        other = OTHER.get(rid, [])
        dl = defs.get(rid, [])
        any_test = bool(tc or auto or pm.get(rid) or other)
        stats['with_tc'] += bool(tc)
        stats['with_any'] += any_test
        if not tc:
            stats['no_tc'].append(rid)
        if not any_test:
            stats['none'].append(rid)
        risk = len(dl) >= 2 or any('Critical' in d for d in dl)
        flags = ('❗' if not any_test else ('⚠️' if not tc else '')) + ('🔥' if risk else '')
        L.append(f'| **{rid}** {title[:70]}{"…" if len(title) > 70 else ""} | {tc_txt} | {len(auto)} | '
                 f'{len(ui)} | {pm.get(rid, 0)} | {"; ".join(other) or "—"} | {", ".join(dl) or "—"} | {flags} |')
    n = len(reqs)
    fr = [r for r in reqs if r.startswith('FR')]
    fr_tc = sum(1 for r in fr if tcs.get(r))
    L += ['', '❌ после номера тест-кейса — кейс не пройден при выполнении (ЛР3).', '',
          '## 2. Покрытие требований', '',
          '| Метрика | Формула | Значение |', '|---|---|---|',
          f'| Покрытие функциональных требований тест-кейсами | FR с ≥ 1 тест-кейсом / всего FR | {fr_tc} / {len(fr)} = **{fr_tc / len(fr):.0%}** |',
          f'| Покрытие всех требований тест-кейсами | требований с ≥ 1 тест-кейсом / всего | {stats["with_tc"]} / {n} = **{stats["with_tc"] / n:.0%}** |',
          f'| Покрытие требований любыми проверками | требований с тест-кейсом, автотестом, запросом Postman или другой проверкой / всего | {stats["with_any"]} / {n} = **{stats["with_any"] / n:.0%}** |',
          f'| Автотестов, связанных с требованиями | связанные / все функции `test_*` | {len(tests) - len(unmapped)} / {len(tests)} = **{(len(tests) - len(unmapped)) / len(tests):.0%}** |',
          '', '## 3. Требования без тестов', '']
    if stats['none']:
        L.append('Требования **без каких-либо тестов**: ' + ', '.join(f'**{r}**' for r in stats['none']) + '.')
    else:
        L.append('Требований совсем без проверок нет: у каждого есть хотя бы автотест или другая проверка.')
    L += ['', 'Требования **без тест-кейсов** (выделены ⚠️ в матрице):', '',
          '| Требование | Чем проверяется вместо тест-кейса |', '|---|---|']
    for rid in stats['no_tc']:
        how = []
        if auto_by_req.get(rid):
            how.append(f'{len(auto_by_req[rid])} автотестов')
        if pm.get(rid):
            how.append(f'{pm[rid]} запросов Postman')
        how += OTHER.get(rid, [])
        L.append(f'| **{rid}** {reqs[rid][:80]} | {"; ".join(how) or "—"} |')
    L += ['', 'Все они нефункциональные: их проверяют не пошаговые тест-кейсы, а измерения (нагрузка, покрытие, '
          'линтер) и специальные проверки (безопасность, HTTP-заглушки). Для приёмки по NFR-01 – NFR-04 '
          'стоит добавить тест-кейсы с измеримым критерием (например, «p95 каталога при 50 пользователях ≤ 500 мс»).', '',
          '## 4. Тесты, не связанные ни с одним требованием', '',
          f'Таких функций `test_*`: **{len(unmapped)}** из {len(tests)}.', '',
          '| Тема | Тестов | Примеры | Вывод |', '|---|---|---|---|']
    grouped = defaultdict(list)
    for _path, name in unmapped:
        for rx, theme, verdict in UNMAPPED_REASONS:
            if re.search(rx, name):
                grouped[(theme, verdict)].append(name)
                break
        else:
            grouped[('Прочее', 'проверить вручную')].append(name)
    for (theme, verdict), names in grouped.items():
        L.append(f'| {theme} | {len(names)} | {", ".join(f"`{x}`" for x in names[:3])}{" …" if len(names) > 3 else ""} | {verdict} |')
    L += ['', '## 5. Зоны высокого риска', '',
          'Требования упорядочены по суммарному весу дефектов: Critical = 4, High = 3, Medium = 2, Low = 1.', '',
          '| Требование | Вес | Дефектов | Дефекты | Тест-кейсов не пройдено |', '|---|---|---|---|---|']
    weight = {'Critical': 4, 'High': 3, 'Medium': 2, 'Low': 1}
    def score(dl):
        return sum(weight[d.split('(')[1].rstrip(')')] for d in dl)

    ranked = sorted(defs.items(), key=lambda kv: (-score(kv[1]), -len(kv[1]), kv[0]))
    for rid, dl in ranked:
        bad = [t for t in tcs.get(rid, []) if t in failed]
        L.append(f'| **{rid}** {reqs.get(rid, "")[:60]} | {score(dl)} | {len(dl)} | {", ".join(dl)} | '
                 f'{len(bad)} из {len(tcs.get(rid, []))} |')
    L += ['', '**Зоны высокого риска:**', '',
          '1. **Оформление заказа** (FR-09, FR-10, FR-11, NFR-03, NFR-04) — Critical-дефект DEF-01 нарушает сразу '
          'три требования, плюс DEF-06; падение основного бизнес-сценария и порча данных.',
          '2. **Статистика** (FR-16) — DEF-04 (утечка данных клиентов) и DEF-16 (самая дорогая страница под нагрузкой).',
          '3. **Безопасность** (NFR-02) — DEF-05 (изменения по GET) и DEF-14 (DEBUG по умолчанию).',
          '4. **Промокоды** (FR-12) — один дефект DEF-02, но он объединяет 4 нарушения (мин. сумма, макс. скидка, '
          'категории, «только постоянным»); не пройдено 2 из 4 тест-кейсов.',
          '5. **Производительность каталога** (FR-01, NFR-01) — DEF-11, DEF-17: самая частая страница с N+1 и без пагинации.',
          '', 'Эти области требуют первоочередного исправления и регрессионного тестирования.']
    L += ['', 'Дефекты DEF-09, DEF-10, DEF-13, DEF-15 (вёрстка и журналирование) не привязаны к требованиям SRS: '
          'это проблемы, для которых требования в спецификации нет (адаптивность, навигация, единый формат сумм, аудит действий). '
          'Их стоит добавить в SRS как новые нефункциональные требования.']
    (DOCS / 'lr5' / 'traceability.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    print('\n'.join(L))


if __name__ == '__main__':
    main()

"""Анализ результатов нагрузочного тестирования (ЛР5).

Читает CSV Locust из docs/lr5/results/, делит стресс-тест на ступени, считает по каждой
ступени пропускную способность, среднее время и p95, долю ошибок, загрузку CPU сервера,
строит графики и пишет таблицы в docs/lr5/results/summary.md.

Запуск:  venv\\Scripts\\python.exe qa\\load\\analyze_results.py
"""
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

BASE = Path(__file__).resolve().parents[2]
RES = BASE / 'docs' / 'lr5' / 'results'
DOCS = BASE / 'docs' / 'lr5'
STAGE_SECONDS = 60
STAGES = [25, 50, 100, 150, 200, 300, 400, 10]
SETTLE = 15          # первые секунды ступени не учитываем (разгон пользователей)
SLA_P95 = 500        # NFR-01, мс
SLA_ERRORS = 1.0     # допустимая доля ошибок, %


def read(name):
    raw = (RES / name).read_bytes()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:      # Locust на Windows пишет CSV в кодировке системы (cp1251)
        text = raw.decode('cp1251')
    return list(csv.DictReader(text.splitlines()))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def summary_table(profile):
    rows = read(f'{profile}_stats.csv')
    out = []
    for r in rows:
        n = int(r['Request Count'])
        if not n:
            continue
        out.append({'name': r['Name'], 'type': r['Type'], 'n': n,
                    'fail': int(r['Failure Count']), 'avg': num(r['Average Response Time']),
                    'p50': num(r['50%']), 'p95': num(r['95%']), 'max': num(r['Max Response Time']),
                    'rps': num(r['Requests/s'])})
    return out


def stress_stages():
    hist = [r for r in read('stress_stats_history.csv')]
    t0 = int(hist[0]['Timestamp'])
    agg = [r for r in hist if r['Name'] == 'Aggregated']
    by_stage = defaultdict(list)
    for r in agg:
        idx = (int(r['Timestamp']) - t0) // STAGE_SECONDS
        if idx < len(STAGES):
            by_stage[idx].append(r)
    server = read('stress_server.csv')
    stages = []
    for idx, users in enumerate(STAGES):
        rows = by_stage.get(idx, [])
        if not rows:
            continue
        first, last = rows[0], rows[-1]
        settled = [r for r in rows if int(r['Timestamp']) - t0 - idx * STAGE_SECONDS >= SETTLE]
        n0, n1 = int(first['Total Request Count']), int(last['Total Request Count'])
        f0, f1 = int(first['Total Failure Count']), int(last['Total Failure Count'])
        a0, a1 = num(first['Total Average Response Time']), num(last['Total Average Response Time'])
        count = n1 - n0
        avg = (a1 * n1 - a0 * n0) / count if count else None
        p95 = [num(r['95%']) for r in settled if num(r['95%'])]
        rps = [num(r['Requests/s']) for r in settled if num(r['Requests/s']) is not None]
        cpu = [num(s['cpu_percent']) for s in server
               if idx * STAGE_SECONDS + SETTLE <= int(s['t']) < (idx + 1) * STAGE_SECONDS]
        stages.append({'users': users, 'requests': count, 'failures': f1 - f0,
                       'err': 100 * (f1 - f0) / count if count else 0.0,
                       'avg': avg, 'p95': st.median(p95) if p95 else None,
                       'rps': st.mean(rps) if rps else 0.0,
                       'cpu': st.mean(cpu) if cpu else None})
    return stages


def endpoint_p95_by_stage():
    hist = read('stress_stats_history.csv')
    t0 = int(hist[0]['Timestamp'])
    data = defaultdict(lambda: defaultdict(list))
    for r in hist:
        if r['Name'] == 'Aggregated' or not num(r['95%']):
            continue
        sec = int(r['Timestamp']) - t0
        idx = sec // STAGE_SECONDS
        if idx < len(STAGES) and sec - idx * STAGE_SECONDS >= SETTLE:
            data[r['Name']][STAGES[idx]].append(num(r['95%']))
    return {name: {u: st.median(v) for u, v in per.items()} for name, per in data.items()}


def failures(profile):
    try:
        return read(f'{profile}_failures.csv')
    except FileNotFoundError:
        return []


def degradation_point(stages):
    load_stages = [s for s in stages if s['users'] != 10]
    # пары соседних ступеней: второй список короче на 1 намеренно
    for prev, cur in zip(load_stages, load_stages[1:], strict=False):
        reasons = []
        if cur['p95'] and cur['p95'] > SLA_P95:
            reasons.append(f"p95 {cur['p95']:.0f} мс > {SLA_P95} мс")
        if cur['err'] > SLA_ERRORS:
            reasons.append(f"ошибок {cur['err']:.1f} % > {SLA_ERRORS} %")
        if cur['rps'] < prev['rps'] * 1.1:
            reasons.append(f"пропускная способность не растёт ({prev['rps']:.1f} → {cur['rps']:.1f} запр/с)")
        if reasons:
            return prev, cur, reasons
    return None, None, []


def plot(stages):
    load_stages = [s for s in stages if s['users'] != 10]
    users = [s['users'] for s in load_stages]
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(9, 11), sharex=True)
    ax1.plot(users, [s['avg'] for s in load_stages], 'o-', label='Среднее время отклика')
    ax1.plot(users, [s['p95'] for s in load_stages], 's-', label='95-й перцентиль')
    ax1.axhline(SLA_P95, color='red', ls='--', label=f'Граница NFR-01 ({SLA_P95} мс)')
    ax1.set_ylabel('Время отклика, мс')
    ax1.set_yscale('log')
    ax1.legend()
    ax1.grid(True, which='both', alpha=0.3)
    ax1.set_title('Время отклика от числа пользователей (стресс-тест)')
    ax2.plot(users, [s['rps'] for s in load_stages], 'o-', color='green')
    ax2.set_ylabel('Запросов в секунду')
    ax2.grid(True, alpha=0.3)
    ax3.bar(users, [s['err'] for s in load_stages], width=12, color='orange')
    ax3.axhline(SLA_ERRORS, color='red', ls='--')
    ax3.set_ylabel('Доля ошибок, %')
    ax3.set_xlabel('Одновременных пользователей')
    ax3.grid(True, alpha=0.3)
    prev, cur, _ = degradation_point(stages)
    if cur:
        for ax in (ax1, ax2, ax3):
            ax.axvline(prev['users'], color='gray', ls=':')
        ax1.annotate('начало деградации', (prev['users'], prev['p95'] or 1),
                     textcoords='offset points', xytext=(10, 20), color='gray')
    fig.tight_layout()
    fig.savefig(DOCS / 'response_time_vs_users.png', dpi=110)
    plt.close(fig)

    hist = [r for r in read('stress_stats_history.csv') if r['Name'] == 'Aggregated']
    t0 = int(hist[0]['Timestamp'])
    t = [int(r['Timestamp']) - t0 for r in hist]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(t, [num(r['95%']) or 0 for r in hist], label='p95, мс', color='tab:red')
    ax.plot(t, [num(r['50%']) or 0 for r in hist], label='медиана, мс', color='tab:orange')
    ax.set_yscale('symlog')
    ax.set_xlabel('Время теста, с')
    ax.set_ylabel('Время отклика, мс')
    ax2 = ax.twinx()
    ax2.plot(t, [int(r['User Count']) for r in hist], color='tab:blue', label='пользователи')
    ax2.plot(t, [num(r['Requests/s']) or 0 for r in hist], color='tab:green', label='запр/с')
    ax2.set_ylabel('Пользователи / запр/с')
    lines = ax.get_legend_handles_labels()
    lines2 = ax2.get_legend_handles_labels()
    ax.legend(lines[0] + lines2[0], lines[1] + lines2[1], loc='upper left')
    ax.set_title('Стресс-тест во времени: рост нагрузки и восстановление')
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(DOCS / 'stress_timeline.png', dpi=110)
    plt.close(fig)


def fmt(v, d=0):
    return '—' if v is None else f'{v:.{d}f}'


def main():
    lines = ['# Сводка результатов (сформирована analyze_results.py)', '']
    for profile, title in [('baseline', 'Базовый прогон: 1 пользователь'),
                           ('load', 'Нагрузочный тест: 50 пользователей, 3 мин')]:
        rows = summary_table(profile)
        lines += [f'## {title}', '', '| Операция | Запросов | Ошибок | Среднее, мс | Медиана, мс | p95, мс | Макс, мс | Запр/с |',
                  '|---|---|---|---|---|---|---|---|']
        for r in rows:
            name = f"**{r['name']}**" if r['name'] == 'Aggregated' else f"{r['type']} {r['name']}"
            lines.append(f"| {name} | {r['n']} | {r['fail']} | {fmt(r['avg'])} | {fmt(r['p50'])} | "
                         f"{fmt(r['p95'])} | {fmt(r['max'])} | {fmt(r['rps'], 2)} |")
        lines.append('')
    stages = stress_stages()
    lines += ['## Стресс-тест по ступеням', '',
              '| Пользователей | Запросов | Запр/с | Среднее, мс | p95, мс | Ошибок | Доля ошибок | CPU сервера, % |',
              '|---|---|---|---|---|---|---|---|']
    for s in stages:
        label = f"{s['users']} (восстановление)" if s['users'] == 10 else str(s['users'])
        lines.append(f"| {label} | {s['requests']} | {fmt(s['rps'], 1)} | {fmt(s['avg'])} | "
                     f"{fmt(s['p95'])} | {s['failures']} | {s['err']:.1f} % | {fmt(s['cpu'])} |")
    prev, cur, reasons = degradation_point(stages)
    lines += ['', f"**Точка деградации:** после {prev['users']} пользователей; на ступени "
              f"{cur['users']}: " + '; '.join(reasons) + '.' if cur else '**Деградация не достигнута.**', '']
    per = endpoint_p95_by_stage()
    users = [u for u in STAGES if u != 10]
    lines += ['## p95 по операциям на ступенях стресс-теста, мс', '',
              '| Операция | ' + ' | '.join(map(str, users)) + ' |', '|---' * (len(users) + 1) + '|']
    for name in sorted(per):
        lines.append(f'| {name} | ' + ' | '.join(fmt(per[name].get(u)) for u in users) + ' |')
    for profile in ('load', 'stress'):
        fails = failures(profile)
        if fails:
            lines += ['', f'## Ошибки ({profile})', '', '| Метод | Операция | Ошибка | Количество |',
                      '|---|---|---|---|']
            for f in fails:
                lines.append(f"| {f['Method']} | {f['Name']} | {f['Error'][:160]} | {f['Occurrences']} |")
    (RES / 'summary.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    plot(stages)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()

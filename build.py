"""구조 기록을 원인별 합계로 줄여 data/result.json에 적는다. 주소와 접수번호는 싣지 않는다."""
import collections
import csv
import io
import json
import random
import re
from pathlib import Path

import fetch

HERE = Path(__file__).parent
ALIVE = ('방생', '안락사', '폐사')          # 살아서 센터에 와서 끝까지 간 경우. 폐사체와 DOA(도착했을 때 죽어 있음)는 뺀다
DEAD = ('폐사체', 'DOA')
CAUSES = {'농수로 고립': '농수로에 빠짐', '인공구조물 침입·고립': '건물·시설에 갇힘', '어미를 잃음(미아)': '어미를 잃음',
          '인공구조물에 얽힘': '그물·울타리에 얽힘', '끈끈이': '끈끈이에 붙음', '낚시 쓰레기': '낚싯줄·바늘',
          '기생충 중감염': '개선충 등 기생충', '개, 고양이 공격': '개·고양이 공격', '차량과의 충돌': '차에 치임'}


def read(pid):
    raw = (HERE / 'work' / f'{pid}.raw').read_bytes()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp949', 'replace')
    return [{k.replace(' ', ''): v.strip() for k, v in r.items() if k} for r in csv.DictReader(io.StringIO(text, newline=''))]


def cause(main, detail):
    main = re.sub(r'^[\s-]+', '', main)
    if main == '전선/건물과의 충돌':
        return '방음벽에 부딪힘' if '방음벽' in detail else '유리에 부딪힘' if '유리' in detail else '전선에 부딪힘' if '전선' in detail else '그 밖의 충돌'
    return CAUSES.get(main, '그 밖')


def chungnam():
    seen = {}
    for pid in fetch.CHUNGNAM:
        for r in read(pid):
            seen[r['접수번호']] = {'cause': cause(r['발생원인'], r['발생원인세부사항']), 'sp': r['동물국문명'], 'end': r['구조결과'],
                               'date': r['구조일시'], 'age': r.get('동물연령', ''), 'event': (r['구조일시'], r['동물국문명'], r['발견주소'])}
    return list(seen.values())


def count(rows):
    """[접수, 와 보니 죽어 있음, 살아서 온 수, 방생]"""
    e = collections.Counter(r['end'] for r in rows)
    return [len(rows), sum(e[k] for k in DEAD), sum(e[k] for k in ALIVE), e['방생']]


def interval(rows, times=1000):
    """한 번에 함께 온 무리를 통째로 다시 뽑아 구한 95% 구간(%)."""
    g = collections.defaultdict(list)
    for r in rows:
        if r['end'] in ALIVE:
            g[r['event']].append(r['end'] == '방생')
    ev, rnd = list(g.values()), random.Random(1)
    s = sorted(sum(map(sum, x)) / sum(map(len, x)) for x in ([rnd.choice(ev) for _ in ev] for _ in range(times)))
    return [round(100 * s[int(times * .025)]), round(100 * s[int(times * .975)])]


def ulsan():
    """울산은 원인별 목록에 결과가 없어, 날짜와 동물이 같은 구조 기록과 잇는다. 그날 그 동물이 모두 그 원인일 때만 센다."""
    by = collections.defaultdict(list)
    for r in read(fetch.ULSAN['구조']):
        by[r['구조일자'], r['국명']].append(r['구조결과'])
    out = {}
    for name in ('차량', '전선·건물', '미아'):
        need = collections.Counter((r['구조일자'], r['동물명']) for r in read(fetch.ULSAN[name]))
        ends = [{'end': e} for k, n in need.items() if len(by[k]) == n for e in by[k]]
        out[name] = [sum(need.values())] + count(ends)
    return out


def summary(rows):
    g = collections.defaultdict(list)
    for r in rows:
        g[r['cause']].append(r)
    out = {}
    for k, q in g.items():
        months = collections.Counter(int(r['date'][5:7]) for r in q if r['date'][5:7].isdigit())
        out[k] = {'n': count(q), 'ci': interval(q), 'month': [months[m] for m in range(1, 13)],
                  'sp': collections.Counter(r['sp'] for r in q).most_common(4)}
    deer = {k: count([r for r in q if r['sp'] == '고라니'])[2:] for k, q in g.items()}
    hit = [r for r in rows if '부딪힘' in r['cause'] or r['cause'] == '그 밖의 충돌']
    return {'total': count(rows), 'cause': out, 'deer': deer, 'hit': count(hit), 'ulsan': ulsan(),
            'year': {y: {k: count([r for r in q if r['date'][:4] == y])[2:] for k, q in g.items()} for y in ('2019', '2020', '2021', '2022')}}


if __name__ == '__main__':
    d = summary(chungnam())
    (HERE / 'data').mkdir(exist_ok=True)
    (HERE / 'data/result.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(d['total'], d['hit'], d['ulsan'])
    for k, x in sorted(d['cause'].items(), key=lambda kv: -kv[1]['n'][3] / max(1, kv[1]['n'][2])):
        print(k, x['n'], f"{100 * x['n'][3] / max(1, x['n'][2]):.0f}%", x['ci'], x['month'], x['sp'], '고라니', d['deer'][k])

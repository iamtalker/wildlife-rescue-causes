"""같은 종, 같은 달끼리만 견주어도 원인별 차이가 남는지 본다. 규칙은 결과를 보기 전에 정했다."""
import collections
import json
from pathlib import Path

import numpy as np

import build

KEYS = {'그대로': lambda r: 0, '같은 종': lambda r: r['sp'], '같은 종·같은 달': lambda r: (r['sp'], r['date'][5:7]),
        '같은 종·같은 나이': lambda r: (r['sp'], r['age'])}   # 이것만 앞의 결과를 본 뒤에 더했다
NO_AGE = '0년0월0일'   # 갓 난 새끼가 아니라 대부분 나이를 적지 않은 기록이다(README)
TIMES = 1000


def difference(cells):
    """cells: 칸 -> [원인 수, 원인 방생, 나머지 수, 나머지 방생]. (비율 차이, 견줄 짝이 있는 동물 수)"""
    top = weight = n = 0
    for a, x, b, y in cells.values():
        if a and b:
            w = a * b / (a + b)
            top, weight, n = top + w * (x / a - y / b), weight + w, n + a
    return (top / weight if weight else None), n


def compare(rows, name, key, rnd):
    """함께 온 무리를 통째로 다시 뽑는다. 무리마다 뽑힌 횟수를 정해 칸별 합계를 한꺼번에 낸다."""
    event, cell = {}, {}
    # 무리는 원인이 같은 것끼리 묶는다
    g = np.array([event.setdefault((r['event'], r['cause'] == name), len(event)) for r in rows])
    c = np.array([cell.setdefault(key(r), len(cell)) for r in rows]) * 4 + np.array([0 if r['cause'] == name else 2 for r in rows])
    home = np.array([r['end'] == '방생' for r in rows])

    def once(times):
        w = times[g]
        t = np.bincount(c, w, 4 * len(cell)) + np.bincount(c[home] + 1, w[home], 4 * len(cell))
        return difference(dict(enumerate(t.reshape(-1, 4).tolist())))
    d, n = once(np.ones(len(event)))
    if d is None:
        return [None, 0, None]
    tries = (once(np.bincount(rnd.integers(len(event), size=len(event)), minlength=len(event)))[0] for _ in range(TIMES))
    s = sorted(v for v in tries if v is not None)
    return [round(100 * d), int(n), [round(100 * s[int(len(s) * .025)]), round(100 * s[int(len(s) * .975)])]]


def main():
    rows = [r for r in build.chungnam() if r['end'] in build.ALIVE]
    names = [k for k, n in collections.Counter(r['cause'] for r in rows).items() if n >= 20 and not k.startswith('그 밖')]
    rnd = np.random.default_rng(1)
    out = {c: {k: compare(rows, c, f, rnd) for k, f in KEYS.items()} for c in names}
    known = [r for r in rows if r['age'] != NO_AGE]
    for c in names:
        out[c]['나이를 적은 것만'] = compare(known, c, KEYS['같은 종·같은 나이'], rnd)
    return out


if __name__ == '__main__':
    d = main()
    (Path(__file__).parent / 'data/matched.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    for c, v in d.items():
        print(c, v)

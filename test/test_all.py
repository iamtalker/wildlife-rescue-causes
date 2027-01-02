import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build

RAW = (ROOT / 'data/result.json').read_text(encoding='utf-8')
D = json.loads(RAW)
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')
C = D['cause']
M = json.loads((ROOT / 'data/matched.json').read_text(encoding='utf-8'))


class Rules(unittest.TestCase):
    def test_cause(self):
        self.assertEqual(build.cause(' - 차량과의 충돌', ''), '차에 치임')
        self.assertEqual(build.cause('전선/건물과의 충돌', '방음벽 유리 충돌'), '방음벽에 부딪힘')
        self.assertEqual(build.cause('전선/건물과의 충돌', '유리창 충돌 추정'), '유리에 부딪힘')
        self.assertEqual(build.cause('덫', ''), '그 밖')

    def test_count(self):
        self.assertEqual(build.count([{'end': e} for e in ('방생', '폐사', 'DOA', '폐사체', '이첩')]), [5, 2, 2, 1])

    def test_interval_keeps_groups_together(self):
        flock = [{'end': '방생', 'event': 1}] * 50 + [{'end': '폐사', 'event': 2}] * 50
        self.assertEqual(build.interval(flock), [0, 100])


class Matching(unittest.TestCase):
    def test_species_mix_disappears(self):
        try:
            import matched
        except ImportError:
            self.skipTest('numpy 없음')
        # 종마다 방생 비율이 원인과 상관없이 같으면(가 90%, 나 10%), 섞인 비율이 달라도 차이는 0이어야 한다
        rows = []
        for sp, cause, n, home in (('가', 'x', 40, 36), ('가', 'y', 10, 9), ('나', 'x', 10, 1), ('나', 'y', 40, 4)):
            rows += [{'sp': sp, 'cause': cause, 'date': '2020-01', 'age': '', 'end': '방생' if i < home else '폐사',
                      'event': (sp, cause, i)} for i in range(n)]
        rnd = matched.np.random.default_rng(1)
        self.assertEqual(matched.compare(rows, 'x', matched.KEYS['그대로'], rnd)[0], 48)
        self.assertEqual(matched.compare(rows, 'x', matched.KEYS['같은 종'], rnd)[0], 0)


class Numbers(unittest.TestCase):
    def test_totals(self):
        self.assertEqual(sum(x['n'][0] for x in C.values()), D['total'][0])
        self.assertEqual(D['total'][0], 5634)
        self.assertEqual(D['total'][0] - D['total'][1] - D['total'][2], 22)

    def test_table(self):
        rows = re.findall(r'\| ([^|]+) \| ([\d,]+) \| ([\d,]+) \| (\d+)% \| (\d+)~(\d+)% \|', README)
        self.assertEqual(len(rows), 11)
        for k, a, h, p, lo, hi in rows:
            a, h = int(a.replace(',', '')), int(h.replace(',', ''))
            self.assertEqual(([a, h], int(p), [int(lo), int(hi)]), (C[k]['n'][2:], round(100 * h / a), C[k]['ci']))

    def test_same_order_every_year_and_place(self):
        for y in D['year'].values():
            r = lambda k: y[k][1] / y[k][0]
            self.assertTrue(r('차에 치임') < .15 < .7 < min(r('농수로에 빠짐'), r('건물·시설에 갇힘')))
        u = [x[4] / x[3] for x in (D['ulsan'][k] for k in ('차량', '전선·건물', '미아'))]
        self.assertEqual([round(100 * x) for x in u], [21, 59, 81])
        self.assertTrue(C['차에 치임']['n'][3] / 688 < D['hit'][3] / D['hit'][2] < C['어미를 잃음']['n'][3] / C['어미를 잃음']['n'][2])

    def test_text(self):
        self.assertEqual((D['deer']['농수로에 빠짐'], D['deer']['차에 치임'], D['deer']['어미를 잃음']), ([83, 75], [559, 47], [130, 71]))
        self.assertEqual((C['방음벽에 부딪힘']['n'][:2], D['hit'][2:]), ([109, 102], [569, 184]))
        self.assertEqual(dict(C['그물·울타리에 얽힘']['sp'])['고라니'], 131)
        for s in ('83마리 중 75마리', '559마리 중에서는 47마리', '109마리 중 102마리', '191마리 중 131마리', '130마리 중 71마리', '32%'):
            self.assertIn(s, PAGE)

    def test_matched(self):
        def clear(k):
            return all(M[k][t][2][0] > 0 or M[k][t][2][1] < 0 for t in ('같은 종', '같은 종·같은 달'))
        self.assertEqual(len(M), 11)
        self.assertEqual({k for k in M if not clear(k)}, {'유리에 부딪힘', '개선충 등 기생충', '끈끈이에 붙음'})
        for k in M:                                      # 나이를 맞추어도 구분이 같다
            lo, hi = M[k]['같은 종·같은 나이'][2]
            self.assertEqual(lo > 0 or hi < 0, clear(k), k)
        self.assertEqual((M['차에 치임']['같은 종'][0], M['차에 치임']['같은 종'][2]), (-46, [-51, -42]))
        self.assertEqual((M['농수로에 빠짐']['같은 종'][0], M['농수로에 빠짐']['같은 종'][2]), (55, [44, 66]))
        for k in M:                                      # 맞추기 전의 수는 첫 표와 같다
            self.assertEqual(M[k]['그대로'][1], C[k]['n'][2])
        for s in ('46%포인트 낮고', '55%포인트 높아'):
            self.assertIn(s, PAGE)

    def test_known_age_only(self):
        for k in M:                                      # 나이를 적지 않은 기록을 빼도 구분이 같다
            a, b = (M[k][t][2] for t in ('같은 종', '나이를 적은 것만'))
            self.assertEqual(a[0] > 0 or a[1] < 0, b[0] > 0 or b[1] < 0, k)
        self.assertEqual((M['차에 치임']['나이를 적은 것만'][0], M['농수로에 빠짐']['나이를 적은 것만'][0]), (-31, 35))
        for s in ('31%포인트 낮고', '35%포인트 높습니다'):
            self.assertIn(s, PAGE)

    def test_no_address(self):
        self.assertIsNone(re.search(r'[가-힣]+(시|군) [가-힣]+(읍|면|동|리)\b|\d{4}-\d{4}', RAW))


if __name__ == '__main__':
    unittest.main()

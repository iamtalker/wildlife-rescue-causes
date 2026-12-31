"""공공데이터포털에서 충남 14개 시군과 울산의 야생동물 구조 자료를 work/에 받는다. 가입이 필요 없다."""
import concurrent.futures as cf
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

WORK = Path(__file__).parent / 'work'
S = 'https://www.data.go.kr'
CHUNGNAM = ['15109255', '15109256', '15109259', '15109261', '15109263', '15109270', '15109273', '15109274',
            '15109275', '15109276', '15109280', '15109281', '15109282', '15109284']
ULSAN = {'구조': '15089174', '차량': '15116607', '전선·건물': '15130140', '미아': '15149618'}


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0', 'Referer': S + '/'}), timeout=60).read()


def save(pid):
    pk = re.search(r'publicDataDetailPk" value="([^"]+)', get(f'{S}/data/{pid}/fileData.do').decode('utf-8', 'ignore'))[1]
    j = json.loads(get(f'{S}/tcs/dss/selectFileDataDownload.do?' + urllib.parse.urlencode({'publicDataPk': pid, 'publicDataDetailPk': pk})))
    q = {'atchFileId': j['atchFileId'], 'fileDetailSn': j['fileDetailSn'], 'dataNm': j['dataSetFileDetailInfo']['dataNm']}
    (WORK / f'{pid}.raw').write_bytes(get(f'{S}/cmm/cmm/fileDownload.do?' + urllib.parse.urlencode(q)))
    return q['dataNm']


if __name__ == '__main__':
    WORK.mkdir(exist_ok=True)
    with cf.ThreadPoolExecutor(4) as ex:
        for n in ex.map(save, CHUNGNAM + list(ULSAN.values())):
            print(n)

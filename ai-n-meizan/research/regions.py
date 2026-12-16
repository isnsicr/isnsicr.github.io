"""Run with a directory of the four original v13 downloads (old-*.json) as argument."""
from pathlib import Path
import sys,json,gzip,hashlib
root=Path(__file__).resolve().parents[1]
data=root/'data'
source=Path(sys.argv[1])
def read(k):return json.loads((source/('old-'+k+'.json')).read_text())
def write(k,obj):
 (data/(k+'.json.gz')).write_bytes(gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
prefs=read('prefectures')
cities=read('municipalities')
members=read('municipality-membership')
old=read('all-summits')
meta=json.loads((data/'meta.json').read_text())
assert len(prefs)==47 and len(old)==len(members)==meta['count']
codes={c['code']:c for c in cities}
assert len(codes)==len(cities) and all(k in codes for v in members for k in v)
seen=set()
for j in range((len(old)+meta['size']-1)//meta['size']):
 for row in json.loads(gzip.decompress((data/f'r{j}.json.gz').read_bytes())):
  i=row[0]
  assert i not in seen and old[i][:4]==row[2:6]
  seen.add(i)
assert len(seen)==len(old)
for c in cities:
 if 'children' in c:
  children=set(c['children'])
  assert all((c['code'] in v)==bool(children.intersection(v)) for v in members)
write('areas',dict(prefs=prefs,cities=[{k:v for k,v in c.items() if k!='path'} for c in cities]))
write('membership',members)
for j in range(4):
 write(f'boundaries{j}',{c['code']:c['path'] for i,c in enumerate(cities) if i%4==j and c.get('path')})
print(len(seen),len(cities),sum(not v for v in members))

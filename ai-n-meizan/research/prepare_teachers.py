from pathlib import Path
import numpy as np,pandas as pd,json,re,csv,unicodedata
from scipy.spatial import cKDTree
root=Path('../v14_inputs')
load=lambda f:json.loads((root/f).read_text())
d=load('old-all-summits.json')
mem=load('old-prefecture-membership.json')
pref={p['code']:p['name'] for p in load('old-prefectures.json')}
assert len(mem)==len(d)==103536
coords={tuple(r[:2]):i for i,r in enumerate(d)}
assert len(coords)==len(d) and np.array_equal(np.load(root/'old-ai_n_meizan_v13.npz')['score'],[r[5] for r in d])
def xyz(a,b):
 p,l=np.radians([a,b])
 return 6371000*np.array([np.cos(p)*np.cos(l),np.cos(p)*np.sin(l),np.sin(p)])
tree=cKDTree(xyz(*np.array(list(coords)).T).T)
s=(root/'source.html').read_text().split('「日本五百名山」一覧')[-1].split('【コラム】')[0]
src={}
for region,body in re.findall(r'<strong>([^<]+)</strong>：([^<]+)',s):
 for part in body.split('／'):
  n,name=part.strip().split(maxsplit=1)
  assert int(n) not in src
  src[int(n)]=(region,name)
assert sorted(src)==list(range(1,502)),set(range(1,502))-set(src)
def norm(x):
 return re.sub(r'\s','',unicodedata.normalize('NFKC',x)).translate(str.maketrans('ヶヵが嶽ノッ峯','ケケケ岳のツ峰'))
def tokens(x):return set(filter(None,[norm(x),*re.split('[()・<>、]',norm(x))]))
def dec(x):
 v=int(x)
 return v//10000+v//100%100/60+v%100/3600
refs=[]
for r in csv.reader(open('map-jpn-org/mt.csv')):
 refs.append(('GSI'+r[0],r[4]+'（'+r[6]+'）' if r[6] else r[4],dec(r[8]),dec(r[9]),float(r[7]),r[2]))
for i,r in enumerate(d):
 if r[6]:refs.append(('v13:'+str(i),r[6],*r[:3],''))
official=pd.read_csv('official.csv',encoding='cp932')
for r in official.itertuples(index=False,name=None):
 name=r[2].replace('＜','<').replace('＞','>')
 refs.append(('2026:'+str(r[0]),name.split('<')[-1].rstrip('>'),float(r[7]),float(r[8]),float(r[4]),name.split('<')[0] if '<' in name else ''))
for r in csv.reader(open('geonames.tsv'),delimiter='\t'):
 for title in r[3].split(','):
  if re.search('[一-龥]',title):
   refs.append(('GeoNames:'+r[0],title,float(r[4]),float(r[5]),float(r[15] or 'nan'),''))
from collections import defaultdict
index=defaultdict(set)
for ref in refs:
 for tok in tokens(ref[1])|tokens(ref[-1]):index[tok].add(ref)
audit=[];mapping=[]
for n,(region,name) in sorted(src.items()):
 ids=set()
 aliases={7:14,28:84,42:117,91:242,94:219,172:307,187:427,208:444,240:469,242:471,286:561,375:713}
 extra=[r for r in refs if n in aliases and r[0]=='2026:'+str(aliases[n])]
 for source,title,a,b,h,group in sorted(set.union(set(extra),*(index[t] for t in tokens(name)))):
  if not extra and not tokens(name)&(tokens(title)|tokens(group)):continue
  dist,idx=tree.query(xyz(a,b),k=2)
  i=int(idx[0])
  if not any(pref[k].startswith(t) for k in mem[i] for t in region.split('・')):continue
  specific=norm(name).split('(')[-1].rstrip(')') if '(' in norm(name) else None
  match=not source.startswith('GeoNames') and bool(tokens(name)&tokens(title)) and (not specific or specific in tokens(title) or norm(name)==norm(title)) and dist[0]<=250 and abs(d[i][2]-h)<=100 and dist[1]>250
  if n in aliases:
   match=source=='2026:'+str(aliases[n]) and dist[0]<250 and abs(d[i][2]-h)<100 and dist[1]>250
  audit.append([n,name,region,source,title,group,a,b,h,i,d[i][6],dist[0],dist[1],d[i][2]-h,match])
  if match:ids.add(i)
 # Official points for adjacent summits 353 and 354 contradict the old displayed name.
 if n==218:ids.clear()
 # Only suggest these representative peaks for review. No identity is certified by this step.
 representatives={4:390,6:635,48:40,72:82,88:19,96:86,117:14,123:198,127:89,133:42,138:151,146:152,157:52,163:814,199:291,201:10,236:213,282:76,284:150,458:155,479:35}
 if n in representatives:
  ids={a[9] for a in audit if a[0]==n and a[9]==representatives[n] and a[11]<=250 and abs(a[13])<=100}
 if not ids and n!=218:
  ids={a[9] for a in audit if a[0]==n and a[3].startswith('GeoNames:') and a[11]<150 and a[12]>250 and abs(a[13])<60 and '・' not in name}
 if n in (14,84):
  primary='旭岳' if n==14 else '熊野岳'
  ids={a[9] for a in audit if a[0]==n and a[3].startswith('2026:') and a[4]==primary and a[11]<250 and abs(a[13])<100}
 mapping.append([n,name,region,next(iter(ids)) if len(ids)==1 else None,'candidate' if len(ids)==1 else 'review'])
out=pd.DataFrame(mapping,columns=['number','name','region','id','status'])
out.id=out.id.astype('Int64')
out.loc[out.id.notna()&out.id.duplicated(False),'status']='collision'
out.to_csv('v14_teacher_mapping.csv',index=False)
pd.DataFrame(audit,columns='number name region source title group lat lon H id peak distance_m second_m dh match'.split()).to_csv('v14_teacher_mapping_audit.csv',index=False)
T=[{i for i,r in enumerate(d) if r[8]==k} for k in [7,6,5]]
T.append(set(map(int,out[out.status=='candidate'].id)))
T.append({coords[(r.candidate_latitude,r.candidate_longitude)] for r in pd.read_csv(root/'old-yamakei-matching.csv').itertuples()})
S=[set.union(*T[:k]) for k in range(1,6)]
print(out.status.value_counts(),[len(t) for t in T],[len(t) for t in S])
Path('v14_teacher_hierarchy.json').write_text(json.dumps(dict(verified=False,source='v13 tiers 7,6,5; provisional S4; matched Japan 1000 coordinates',T=list(map(sorted,T)),S=list(map(sorted,S)))))

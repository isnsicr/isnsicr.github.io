from pathlib import Path
import json, gzip, numpy as np, pandas as pd, shutil, hashlib
from fit.validate_model import check
from select_features import load
out=Path('release/data')
fit=Path('fit')
def write(name,data):
 b=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
 (out/name).write_bytes(gzip.compress(b,compresslevel=6,mtime=0) if name.endswith('.gz') else b)
def old(f):return json.loads(Path('../v14_inputs/old-'+f+'.json').read_text())
X,y,names,ids,key=load()
model=dict(np.load(fit/'trained.npz'))
score=np.load(fit/'scores.npz')
assert key==score['key']==model['key'] and np.array_equal(ids,score['id'])
scores=score['score']
order,tiers=check(X,y,names,ids,model,scores)
r=pd.read_csv(fit/'ranking.csv',float_precision='round_trip')
assert np.array_equal(r.id,ids[order]) and np.array_equal(r.score,scores[order])
vis=pd.read_csv('visibility.csv',float_precision='round_trip',index_col='id')
d=old('all-summits')
mem=old('prefecture-membership')
prefs=[{'code':a['code'],'name':a['name']} for a in old('prefectures')]+[{'code':0,'name':'所属未設定'}]
counts=np.zeros(48,int)
rows=[]
aliases=pd.read_csv('adopted_mapping.csv').dropna(subset=['id']).set_index('id').name.to_dict()
for rank,i in enumerate(order,1):
 p=d[i];codes=mem[i] or [0]
 counts[codes]+=1
 ranks=counts[codes].tolist()
 assert ranks==json.loads(r.local.iloc[rank-1])
 name=p[6] or aliases.get(i,'')
 if i==278:name='北奥千丈岳'
 rows.append([int(i),name,*p[:5],*vis.loc[i].tolist(),codes,float(scores[i]),rank,ranks,int(y[i])])
size=2500
for j,start in enumerate(range(0,len(rows),size)):
 end=start+size
 write(f'r{j}.json.gz',rows[start:end])
 (out/f'x{j}.bin.gz').write_bytes(gzip.compress(X[order[start:end]].astype('<f8').tobytes(),compresslevel=6,mtime=0))
study=json.loads(Path('aic.json').read_text())
best=study['history'][0]
assert best['aic']==model['aic'] and len(set(tuple(a['cols']) for a in study['history']))==len(study['history'])
write('aic.json.gz',study)
background=np.random.default_rng(1401).choice(len(X),16,replace=False)
m={k:v.tolist() for k,v in model.items()}
m['background']=X[background].tolist()
m['background_ids']=background.tolist()
write('model.json.gz',m)
write('meta.json',dict(size=size,count=len(rows),prefs=prefs,names=names.tolist(),version='v14',selected=m['names'],centers=len(m['c']),ell=m['ell'],aic=m['aic'],sets=len(study['history']),parameters=best['parameters'],logL=best['logL']))
# Check the actual public payload, including feature binary round trips.
public=[];z=[]
for j in range((len(rows)+size-1)//size):
 public.extend(json.loads(gzip.decompress((out/f'r{j}.json.gz').read_bytes())))
 z.append(np.frombuffer(gzip.decompress((out/f'x{j}.bin.gz').read_bytes()),dtype='<f8').reshape(-1,26))
assert np.array_equal(np.vstack(z),X[order])
assert public==rows and np.array_equal([p[0] for p in public],ids[order])
assert np.array_equal(np.lexsort(([p[0] for p in public],[-p[11] for p in public])),np.arange(len(rows)))
for k,t in zip(range(5,0,-1),tiers):
 assert {p[0] for p in public[:t['size']]}==set(ids[y>=k])
write('validation.json',dict(version='v14',key=key,in_sample=True,provisional=True,adopted=445,unassigned=56,tiers=tiers,rank_roundtrip=True,model_replay=True,count=len(rows),unassigned_prefecture=int(counts[0]),monotonic=m['w'],ties=len(rows)-len(set(scores))))
print(tiers,counts[0],len(set(scores)),rows[:2])

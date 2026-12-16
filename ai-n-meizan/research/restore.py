"""Run from research/ in the published tree. Restore by explicit ID and verify model outputs."""
from pathlib import Path
import numpy as np,pandas as pd,json,gzip,hashlib
from train_model import predict,margins
from threadpoolctl import threadpool_limits
root=Path('..')
manifest=json.loads((root/'DATA_MANIFEST.json').read_text())
for item in manifest['files']:
 b=(root/item['path']).read_bytes()
 if hashlib.sha256(b).hexdigest()!=item['sha256']:raise ValueError(item['path'])
data=root/'data'
def read(f):return json.loads(gzip.decompress((data/f).read_bytes()))
meta=json.loads((data/'meta.json').read_text())
rows=[];parts=[]
for j in range((meta['count']+meta['size']-1)//meta['size']):
 group=read(f'r{j}.json.gz')
 parts.append(np.frombuffer(gzip.decompress((data/f'x{j}.bin.gz').read_bytes()),dtype='<f8').reshape(len(group),26))
 rows.extend(group)
d=pd.DataFrame(rows,columns='id name latitude longitude H P I Jut_area A_vis GlobalAvis pref_codes score rank local level'.split())
assert d.id.is_unique and d.id.size==103536 and np.array_equal(d['rank'],np.arange(1,len(rows)+1))
ix=np.argsort(d.id.values)
X=np.vstack(parts)[ix]
d=d.iloc[ix].set_index('id')
assert np.array_equal(d.index,np.arange(103536)) and np.isfinite(X).all()
assert np.allclose(X[:,-3:],np.log1p(d[['Jut_area','A_vis','GlobalAvis']]))
d.pref_codes=d.pref_codes.map(lambda codes:'|'.join(map(str,codes)))
d[['latitude','longitude','H','P','I','name','pref_codes']].to_csv('candidates.csv')
d[['Jut_area','A_vis','GlobalAvis']].to_csv('visibility.csv')
m={k:np.array(v) for k,v in read('model.json.gz').items() if k not in ('background','background_ids')}
assert np.all(m['w']>=0) and 0<=m['a']<=1
with threadpool_limits(limits=4):score=predict(X,m)
assert np.allclose(score,d.score,rtol=1e-10,atol=1e-10)
assert np.array_equal(np.lexsort((d.index,-score)),np.argsort(d['rank'].values))
s=json.loads(Path('adopted.json').read_text())['S']
assert all(set(d.index[d.level>=i])==set(t) for i,t in zip(range(5,0,-1),s))
gaps=margins(score,d.level.values)
assert min(gaps)>0
print('national replay',len(rows),gaps)
np.savez_compressed('features_L_sensitivity.npz',id=d.index.values,X=X,names=np.array(meta['names']))
np.savez_compressed('public_model.npz',**m)
Path('published_aic.json').write_text(json.dumps(read('aic.json.gz')))

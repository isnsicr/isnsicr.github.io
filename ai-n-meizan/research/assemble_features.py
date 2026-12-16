from pathlib import Path
import json,numpy as np,pandas as pd,sqlite3
from compute_visibility import key,rows,files
root=files[2].parent
base=json.loads(Path('../v14-site/ai-n-meizan/research/v14_feature_audit.json').read_text())['base_features']
vis=['Jut_area','A_vis','GlobalAvis']
v13=np.load(root/'old-ai_n_meizan_v13.npz')
raw=np.fromfile(root/'old-regional-features.bin',dtype='<f8').reshape(len(rows),16)
assert np.isfinite(raw).all() and np.array_equal(v13['score'],[r[5] for r in rows])
for j,k in enumerate([3,4,9,10,11]):
 values=[r[k] if r[k] is not None else 1 for r in rows]
 assert np.ptp(raw[:,j]-(np.log if j<2 else np.log1p)(values))<1e-10
pref=json.loads((root/'old-prefecture-membership.json').read_text())
d=pd.DataFrame([r[:5]+[r[6]] for r in rows],columns='latitude longitude H P I name'.split())
d.index.name='id'
d['pref_codes']=['|'.join(map(str,m)) for m in pref]
d.to_csv('candidates.csv')
F=pd.DataFrame(raw,columns=v13['feature_names']).drop(columns=vis)
F['H']=d.H
print('absent from v13 only',set(base)-set(F),'missing names',d.name.fillna('').eq('').sum(),'empty pref',sum(not m for m in pref))
F.to_csv('recovered_v13_centered_plus_raw_H.csv',index_label='id')
for file in [root/'v14_features_partial.npz',root/'features_v2.npz']:
 if not file.exists():continue
 a=np.load(file)
 if 'F_base' in a:
  coords=pd.MultiIndex.from_arrays([a['latitude'],a['longitude']])
  mat,names=a['F_base'],a['base_names'].tolist()
 else:
  table=pd.read_csv(file.with_name('japan_fabdem_alpha2_all.csv'))
  coords=pd.MultiIndex.from_frame(table[['latitude','longitude']])
  mat,names=a['F'],a['names'].tolist()
 ids=coords.get_indexer(pd.MultiIndex.from_frame(d[['latitude','longitude']]))
 assert coords.is_unique and min(ids)>=0 and len(coords)==len(d)==len(mat)
 assert sorted(base)==sorted(names) and np.isfinite(mat).all()
 F=pd.DataFrame(mat[ids],columns=names)[base]
 for name in set(base)&set(v13['feature_names']):
  assert np.corrcoef(F[name],raw[:,list(v13['feature_names']).index(name)])[0,1]>.99999,name
 break
con=sqlite3.connect('file:visibility.db?mode=ro',uri=True)
v=pd.read_sql_query('select id,j Jut_area,a A_vis,g GlobalAvis from result where hash=?',con,params=[key],index_col='id')
assert v.index.is_unique and set(v.index)==set(d.index) and np.isfinite(v).all().all() and (v>=0).all().all()
v=v.reindex(d.index)
v.to_csv('visibility.csv')
print(v.describe())
if set(F)!=set(base):raise SystemExit('Base data incomplete. No training matrix created.')
X=F[base].join(np.log1p(v),validate='one_to_one')
assert X.shape==(103536,26) and np.isfinite(X).all().all() and X.std().min()>0
np.savez_compressed('features.npz',id=d.index.to_numpy(),X=X.to_numpy(),names=np.array(X.columns,dtype=str))

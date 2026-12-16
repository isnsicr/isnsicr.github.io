import json, numpy as np,pandas as pd
from pathlib import Path
p=Path('recovery')
d=pd.read_csv('candidates.csv').set_index('id')
t=pd.read_csv(p/'v14_national_labels_rechecked.csv').set_index('row_id')
c=['latitude','longitude']
def index(frame):
 ix=pd.MultiIndex.from_frame(frame[c]);assert ix.is_unique and len(ix)==103536
 return ix
def align(frame):
 i=index(frame).get_indexer(index(d))
 assert min(i)>=0
 return i
i=align(t)
t=t.iloc[i]
assert t.index.is_unique and np.array_equal(d[['H','P']],t[['elevation_m','prominence_m']])
v=pd.read_csv(p/'v2/japan_fabdem_alpha2_all.csv')
j=align(v)
assert np.array_equal(d[['H','P']],v.iloc[j][['elevation_m','prominence_m']])
a=np.load('features.npz');b=np.load(p/'features_v2.npz');u=np.load(p/'v14_features_partial.npz')
k=align(pd.DataFrame({q:u[q] for q in c}))
X=a['X'];names=list(a['names'])
assert np.array_equal(a['id'],d.index) and np.array_equal(b['names'],u['base_names']) and names[:23]==list(b['names'])
assert np.array_equal(b['F'][j],u['F_base'][k]) and np.array_equal(X[:,:23],b['F'][j])
assert np.allclose(X[:,:23].mean(0),0,atol=1e-9)
for q in ['H','P','I']:
 x=np.log(d[q].fillna(1).values)
 assert np.allclose(x-x.mean(),X[:,names.index(q)],atol=1e-9)
vis=pd.read_csv('visibility.csv',float_precision='round_trip').set_index('id').loc[d.index]
assert np.array_equal(np.log1p(vis),X[:,23:]) and np.isfinite(X).all()
pd.DataFrame(X,columns=names).agg(['min','max','mean','std','count']).T.to_csv('feature_stats.csv')
cross=pd.DataFrame({'id':d.index,'row_id':t.index,'v2_rank':v.iloc[j]['rank'].values,'old_level':t.old_level.values,'provisional_level':t.provisional_v14_level.values})
cross.to_csv('id_crosswalk.csv',index=False)
S=list(map(set,json.load(open('v14_teacher_hierarchy.json'))['S']))
other=[set(cross.id[(cross.provisional_level>0)&(cross.provisional_level<=x)]) for x in [100,199,300,501,1041]]
m=pd.read_csv('v14_teacher_mapping.csv').dropna(subset=['id']).set_index('id')
diff=sorted(set.union(*(x^y for x,y in zip(S,other))))
cross.loc[diff].join(m,on='id').to_csv('teacher_differences.csv',index=False)
r=dict(shape=X.shape,nonfinite=int((~np.isfinite(X)).sum()),changed_ids=int(sum(d.index!=t.index)),verified=int(t.is_verified_v14.sum()),sets=[dict(local=len(x),archive=len(y),local_only=len(x-y),archive_only=len(y-x)) for x,y in zip(S,other)],missing_saddle=int((v.saddle_latitude==0).sum()))
print(r)
Path('recovery_audit.json').write_text(json.dumps(r,indent=2))
old=json.loads(Path('../v14_inputs/old-all-summits.json').read_text())
cross['tier']=[r[8] for r in old]
pd.crosstab(cross.old_level,cross.tier).to_csv('old_tier_audit.csv')
assert np.array_equal(cross.old_level,[{7:100,6:199,5:300,0:0}.get(x,1041) for x in cross.tier])
delta=cross.loc[diff].join(m,on='id')
for n,(x,y) in enumerate(zip(S,other),1):
 delta[f'local_S{n}']=delta.id.isin(x)
 delta[f'archive_S{n}']=delta.id.isin(y)
delta.to_csv('teacher_differences.csv',index=False)
c=pd.read_csv('checkpoint_audit.csv').merge(cross,left_on='apparent_id',right_on='row_id',validate='one_to_one')
assert len(c)==500
c=c.join(vis,on='id')
c.to_csv('checkpoint_crosswalk.csv',index=False)
print('checkpoint A matches within 0.01 km2:',(abs(c.old_A-c.A_vis)<.01).sum())
# Keep recovered features intact. Exclude the invalid sentinel from the fitted location statistic.
v=v.iloc[j].reset_index(drop=True)
bad=(v.saddle_latitude==0)&(v.saddle_longitude==0)
p1,p2,dl=np.radians([v.latitude,v.saddle_latitude,v.longitude-v.saddle_longitude])
dist=12742*np.arcsin(np.sqrt(np.sin((p1-p2)/2)**2+np.cos(p1)*np.cos(p2)*np.sin(dl/2)**2))
logL=np.log(np.maximum(.03,dist))
assert np.allclose(logL-logL.mean(),X[:,names.index('L')],atol=1e-6)
fixed=X.copy()
median=np.median(logL[~bad])
logL[bad]=median
fixed[:,names.index('L')]=logL-logL.mean()
np.savez_compressed('features_L_sensitivity.npz',X=fixed,names=a['names'],id=a['id'],missing_saddle=bad.to_numpy(),median_log_km=median)
print('L sensitivity median km',np.exp(median))

from pathlib import Path
import json
import numpy as np
import pandas as pd
p=Path(__file__).resolve().parent
s=p/'v14_inputs'
peaks=pd.read_csv(s/'japan_fabdem_alpha2_all.csv')
base=np.load(s/'v2/features_v2.npz',allow_pickle=False)
assert (s/'v2/japan_fabdem_alpha2_all.csv').read_bytes()==(s/'japan_fabdem_alpha2_all.csv').read_bytes()
assert len(peaks)==len(base['F'])==103536
keys=pd.MultiIndex.from_frame(peaks[['latitude','longitude']]); assert keys.is_unique
# National data only. Regional domestic visibility is deliberately excluded.
cols=['Jut_area','A_vis','GlobalAvis']; values=np.full((len(peaks),3),np.nan)
source=np.full((len(peaks),3),'',dtype='U64')
conflicts=[]
def add(df,lat,lon,col,target,tag):
 idx=keys.get_indexer(pd.MultiIndex.from_arrays([df[lat],df[lon]])); n=0
 for i,v in zip(idx,pd.to_numeric(df[col],errors='coerce')):
  if i<0 or not np.isfinite(v) or v<0: continue
  if np.isfinite(values[i,target]):
   if not np.isclose(values[i,target],v,rtol=1e-8,atol=1e-8): conflicts.append({'row_id':int(i),'feature':cols[target],'retained':float(values[i,target]),'other':float(v),'source':tag})
   continue
  values[i,target]=v;source[i,target]=tag;n+=1
 return {'source':tag,'matched_rows':int((idx>=0).sum()),'added':n}
logs=[]
d=pd.read_csv(s/'ai_n_jut_sample_features.csv');logs.append(add(d,'lat','lon','area_jut',0,'national_jut_sample'))
d=pd.read_csv(s/'global_avis_top100_confirmed.csv');logs.append(add(d,'lat','lon','global_avis_km2',2,'global_avis_top100'))
# Global visibility is invariant under regional clipping, but compare exported values before accepting.
for f in sorted(s.glob('ai-n-meizan-region*.csv')):
 d=pd.read_csv(f)
 if 'global_visible_area_km2' in d: logs.append(add(d,'latitude','longitude','global_visible_area_km2',2,f.name))
# Conflicting observations must not silently pass through as training features.
for c in conflicts:
 i=c['row_id'];j=cols.index(c['feature']);values[i,j]=np.nan;source[i,j]='conflict'
np.savez_compressed(p/'v14_features_partial.npz',F_base=base['F'],base_names=base['names'],visibility_raw=values,visibility_names=np.array(cols),latitude=peaks.latitude.to_numpy(),longitude=peaks.longitude.to_numpy(),visibility_source=source)
labels=pd.read_csv(p/'v14_national_provisional_labels.csv');assert np.array_equal(labels.latitude,peaks.latitude) and np.array_equal(labels.longitude,peaks.longitude)
positive=labels.provisional_v14_level.to_numpy()>0
report={'N':len(peaks),'base_features':base['names'].tolist(),'base_finite':bool(np.isfinite(base['F']).all()),'visibility_coverage':{c:{'available':int(np.isfinite(values[:,j]).sum()),'missing':int(np.isnan(values[:,j]).sum()),'provisional_teacher_available':int(np.isfinite(values[positive,j]).sum())} for j,c in enumerate(cols)},'provisional_teachers':int(positive.sum()),'complete_rows':int(np.isfinite(values).all(1).sum()),'source_counts':logs,'conflicts':conflicts,'training_ready':False,'note':'National Jut and global Avis are raw values; domestic Avis not recovered. Missing values not imputed. Teacher identities provisional.'}
(p/'v14_feature_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='conflicts'},ensure_ascii=False,indent=2));print('conflicts',len(conflicts))
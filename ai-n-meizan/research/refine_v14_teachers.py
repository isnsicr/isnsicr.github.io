from pathlib import Path
import re, unicodedata, json
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
p=Path(__file__).resolve().parent
s=p/'v14_inputs'; a=pd.read_csv(p/'v14_national_matching.csv'); labels=pd.read_csv(p/'v14_national_provisional_labels.csv'); ref=pd.concat([pd.read_csv(s/f).assign(source=f) for f in ('gsi1003_corrected_area_jut.csv','yamakei_corrected_area_jut.csv')],ignore_index=True)
def xyz(lat,lon):
    x,y=np.radians(np.asarray(lat)),np.radians(np.asarray(lon));return 6371*np.column_stack([np.cos(x)*np.cos(y),np.cos(x)*np.sin(y),np.sin(x)])
tree=cKDTree(xyz(labels.latitude,labels.longitude))
def norm(x):return re.sub(r'[\s*＊]','',unicodedata.normalize('NFKC',str(x))).replace('ヶ','ケ').replace('ヵ','ケ').replace('が','ケ').replace('嶽','岳').replace('ノ','の').replace('ッ','ツ')
def tokens(x):return set(filter(None,[norm(x),*map(norm,re.split(r'[（(）)＜＞<>、・]',str(x)))]))
ref['tokens']=ref['山名'].map(tokens)
# Official reference coordinates, degrees/minutes/seconds. Zao uses its representative highest summit.
manual={84:('蔵王山（熊野岳）',(38,8,37),(140,26,24),1841),85:('蔵王山（不忘山（御前岳））',(38,4,32),(140,28,44),1705),476:('くじゅう連山（中岳）',(33,5,9),(131,14,56),1791),477:('くじゅう連山（大船山）',(33,5,42),(131,16,50),1786),491:('霧島山（韓国岳）',(31,56,3),(130,51,42),1700),492:('霧島山（高千穂峰）',(31,53,11),(130,55,8),1574)}
def dec(t):return t[0]+t[1]/60+t[2]/3600
used=set(a.loc[a.status.eq('candidate'),'candidate_row'].astype(int)); proposals=[]
for r in a[a.status.ne('candidate')].itertuples():
    if r.source_id in manual:
        name,x,y,h=manual[r.source_id]; rr=[(name,dec(x),dec(y),h,'GSI https://cyberjapandata.gsi.go.jp/3d/mountain/mountain.html')]
    else:
        # Only currently missing references, not rejected distant matches. Require a literal token match and all named prefectures in the reference record.
        if r.status!='no_reference_coordinate':continue
        prefs=r.prefectures.split('・'); m=ref.tokens.map(lambda z: bool(z&tokens(r.mountain_name))) & ref['地域'].astype(str).map(lambda x: all(t in x for t in prefs))
        rr=list(ref.loc[m,['山名','山頂緯度','山頂経度','標高_m','source']].itertuples(index=False,name=None))
    for name,lat,lon,h,src in rr:
        dist,idx=tree.query(xyz([lat],[lon])[0],k=2); j=int(idx[0]); z=labels.iloc[j]
        proposals.append(dict(source_id=r.source_id,mountain_name=r.mountain_name,ref_name=name,ref_lat=lat,ref_lon=lon,ref_h=h,source=src,row_id=j,latitude=z.latitude,longitude=z.longitude,dem_h=z.elevation_m,distance_m=dist[0]*1000,second_distance_m=dist[1]*1000,height_error=abs(z.elevation_m-h),already_used=j in used,official_manual=r.source_id in manual))
b=pd.DataFrame(proposals); b['accepted']=False
# Do not silently select between alternative summits. A source may have multiple coordinate observations of the same DEM summit.
for sid,g in b.groupby('source_id'):
    ok=g[(g.distance_m<=250)&(g.height_error<=100)&(~g.already_used)]
    if g.row_id.nunique()==1 and len(ok): b.loc[ok.sort_values('distance_m').index[0],'accepted']=True
# Any new collision remains unresolved.
ix=b.index[b.accepted];dups=b.loc[ix,'row_id'].duplicated(False);b.loc[dups[dups].index,'accepted']=False
for r in b[b.accepted].itertuples():
    i=a.index[a.source_id.eq(r.source_id)][0]; j=r.row_id
    a.loc[i,['basis','reference_lat','reference_lon','candidate_row','candidate_lat','candidate_lon','candidate_H','distance_m','second_distance_m','old_level','status','identity_verified']]=['reference_recheck',r.ref_lat,r.ref_lon,j,r.latitude,r.longitude,r.dem_h,r.distance_m,r.second_distance_m,labels.old_level.iloc[j],'candidate',False]
# Rebuild union from the original retained teacher tiers. Do not treat incomplete matching as final truth.
ix=a.loc[a.status.eq('candidate'),'candidate_row'].astype(int).to_numpy();assert len(set(ix))==len(ix)
l=labels.old_level.to_numpy().copy();l[ix]=np.where(np.isin(l[ix],[100,199,300]),l[ix],501);labels['provisional_v14_level']=l;labels['is_verified_v14']=False
b.to_csv(p/'v14_teacher_recheck_candidates.csv',index=False,encoding='utf-8-sig');a.to_csv(p/'v14_national_matching_rechecked.csv',index=False,encoding='utf-8-sig');labels.to_csv(p/'v14_national_labels_rechecked.csv',index=False)
report={'accepted':int(b.accepted.sum()),'manual_accepted':int((b.accepted & b.official_manual).sum()),'status_counts':a.status.value_counts().to_dict(),'cumulative_counts':{str(t):int(((l>0)&(l<=t)).sum()) for t in [100,199,300,501,1041]},'fully_verified':False,'notes':['250 m and 100 m elevation tolerance; unique candidate only','All candidates remain provisional pending publisher and summit identity verification','No v13 national ranks used']}
(p/'v14_teacher_recheck.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(b[b.official_manual][['source_id','ref_name','row_id','distance_m','height_error','accepted']].to_string(index=False));print(b[b.accepted][['source_id','mountain_name','distance_m']].to_string(index=False));print(json.dumps(report,ensure_ascii=False,indent=2))
from train_model import *
import pandas as pd

def check(X,y,names,ids,model,score):
 assert np.array_equal(names[model['cols']],model['names'])
 assert np.array_equal(np.isin(model['names'],list(MONO)),model['mask'])
 assert np.all(model['w']>=0) and 0<=model['a']<=1 and (model['std']>0).all() and model['ell']>0
 with threadpool_limits(limits=4):
  replay=predict(X,model)
 assert np.isfinite(score).all() and np.array_equal(replay,score)
 order=np.lexsort((ids,-score))
 report=[]
 for k,gap in zip(range(5,0,-1),margins(score,y)):
  pos=y>=k;n=int(pos.sum())
  hit=int(pos[order[:n]].sum())
  assert gap>1e-5 and hit==n
  report.append(dict(size=n,margin=gap,precision=hit/n,recall=hit/n))
 return order,report

if __name__=='__main__':
 X,y,names,ids,key=load()
 model=dict(np.load('trained.npz'));s=np.load('scores.npz')
 assert s['key']==model['key']==key and np.array_equal(ids,s['id'])
 order,report=check(X,y,names,ids,model,s['score'])
 d=pd.read_csv('candidates.csv',index_col='id',dtype={'pref_codes':str}).loc[ids[order]].fillna({'pref_codes':'0'})
 assert len(d)==len(ids) and d.index.is_unique and d.pref_codes.notna().all()
 d['score']=s['score'][order];d['rank']=np.arange(1,len(d)+1)
 d['pref_codes']=d.pref_codes.str.split('|')
 long=d.explode('pref_codes')
 assert not long.reset_index().duplicated(['id','pref_codes']).any()
 long['local']=long.groupby('pref_codes').cumcount()+1
 d['local']=long.groupby(level=0).local.agg(list)
 d.to_csv('ranking.csv')
 read=pd.read_csv('ranking.csv',float_precision='round_trip')
 assert np.array_equal(read.score,d.score) and np.array_equal(read.id,ids[order])
 assert np.array_equal(read['rank'],np.arange(1,len(ids)+1))
 for _,group in long.groupby('pref_codes'):
  assert group['rank'].is_monotonic_increasing and np.array_equal(group.local,np.arange(1,len(group)+1))
 Path('validation.json').write_text(json.dumps(dict(key=key,in_sample=True,tiers=report),indent=2))

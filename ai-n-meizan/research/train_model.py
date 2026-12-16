import numpy as np,json
from pathlib import Path
from scipy.spatial.distance import cdist
from scipy.special import expit
from threadpoolctl import threadpool_limits
from select_features import load

MONO={'P','I','Jut_area','A_vis','GlobalAvis'}
def kernel(u,c,ell):return np.exp(cdist(u,c,'sqeuclidean')*(-.5/ell**2))
def gate(z,m):
 return m['a']+(1-m['a'])*expit(z[:,m['mask']]@m['w']+m['b'])
def predict(X,m):
 z=(X[:,m['cols']]-m['mean'])/m['std']
 u=z[:,~m['mask']]
 out=np.empty(len(z))
 for j in range(0,len(z),512):
  s=slice(j,j+512)
  out[s]=np.logaddexp(0,kernel(u[s],m['centers'],m['ell'])@m['c'])
 return gate(z,m)*out

def margins(score,y):
 return [score[y>=k].min()-score[y<k].max() for k in range(5,0,-1)]

def train(X,y,names,r):
 cols=np.array(r['cols']);x=X[:,cols]
 mask=np.isin(names[cols],list(MONO))
 if mask.all():return
 m=dict(cols=cols,mean=x.mean(0),std=x.std(0),mask=mask,a=.35,b=-1.,
        w=np.clip(np.array(r['weights'][:len(cols)])[mask],.15,2.),names=names[cols])
 z=(x-m['mean'])/m['std']
 u=z[:,~mask]
 g=gate(z,m)
 # Generate active interpolation constraints at misranked points.
 # Vary training targets within tiers using the ordinal linear predictor.
 eta=z@np.array(r['weights'][:len(cols)])
 desired=.32+1.30*y+.55*expit((eta-10)/2)
 target=np.log(np.expm1(desired/g))
 for ell in [.65,.45,.35,.18,.08]:
  active=np.flatnonzero(y)
  for iteration in range(12):
   centers=u[active]
   K=kernel(centers,centers,ell)
   K.flat[::len(K)+1]+=1e-8
   m.update(centers=centers,ell=ell,c=np.linalg.solve(K,target[active]))
   score=predict(X,m)
   print(ell,iteration,len(active),margins(score,y),flush=True)
   np.savez_compressed('checkpoint.npz',**m,iteration=iteration,key=r['aic'])
   if np.isfinite(score).all() and min(margins(score,y))>1e-5:return m,score
   gap=np.abs(score-desired)
   gap[active]=0
   add=np.argsort(-gap)[:384]
   add=add[gap[add]>.55]
   if not len(add):break
   active=np.r_[active,add]

if __name__=='__main__':
 X,y,names,ids,key=load()
 study=json.loads(Path('aic.json').read_text())
 assert study['key']==key
 with threadpool_limits(limits=4):
  for r in sorted(study['history'],key=lambda v:v['aic']):
   result=train(X,y,names,r)
   if result:
    model,score=result
    np.savez_compressed('trained.npz',**model,key=key,aic=r['aic'])
    np.savez_compressed('scores.npz',id=ids,score=score,key=key)
    break
  else:raise RuntimeError('No separating model found')

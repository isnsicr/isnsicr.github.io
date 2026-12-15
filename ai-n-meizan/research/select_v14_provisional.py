from pathlib import Path
import numpy as np,pandas as pd,json
from scipy.optimize import minimize
from scipy.optimize._numdiff import approx_derivative
from scipy.special import expit,log_expit
from threadpoolctl import threadpool_limits
p=Path(__file__).resolve().parent
f=np.load(p/'v14_features_partial.npz');d=pd.read_csv(p/'v14_national_labels_rechecked.csv');assert np.array_equal(f['latitude'],d.latitude) and np.array_equal(f['longitude'],d.longitude)
X=f['F_base'];names=f['base_names'].tolist();levels=[0,1041,501,300,199,100];y=np.array([levels.index(x) for x in d.provisional_v14_level]);N=len(y);m=5
mean=X.mean(0);std=X.std(0);X=(X-mean)/std
a=y>0;b=y<m;mid=a&b;cum=np.cumsum(np.bincount(y))[:-1];init=np.log(cum/(N-cum));mandatory={'P','I'}
def fit(cols,prev=None):
 k=len(cols);Z=X[:,cols];ns=[names[c] for c in cols];free=np.flatnonzero(~np.isin(ns,list(mandatory)));T=np.eye(k)
 if len(free):
  ev,V=np.linalg.eigh(Z[:,free].T@Z[:,free]/N);T[np.ix_(free,free)]=V/np.sqrt(np.maximum(ev,1e-12))
 Z=np.ascontiguousarray(Z@T)
 def fun(w):
  gaps=np.exp(w[k+1:]);t=np.r_[w[k],w[k]+np.cumsum(gaps)];eta=Z@w[:k];u=t[y[b]]-eta[b];l=t[y[a]-1]-eta[a]
  val=log_expit(u).sum()+log_expit(-l).sum()+np.log(-np.expm1(-gaps[y[mid]-1])).sum()
  du=np.zeros(N);dl=np.zeros(N);du[b]=expit(-u);dl[a]=-expit(l);g=1/np.expm1(np.minimum(gaps[y[mid]-1],700));du[mid]+=g;dl[mid]-=g
  gt=np.bincount(y[b],weights=du[b],minlength=m)+np.bincount(y[a]-1,weights=dl[a],minlength=m)
  return -val,-np.r_[-Z.T@(du+dl),gt.sum(),np.cumsum(gt[::-1])[::-1][1:]*gaps]
 if prev:
  old,w=prev;x0=np.r_[np.linalg.solve(T,[w[old.index(c)] for c in cols]),w[len(old):]]
 else:x0=np.r_[np.zeros(k),init[0],np.log(np.diff(init))]
 bounds=[(0,None) if n in mandatory else (None,None) for n in ns]+[(None,None)]+[(-15,6)]*(m-1)
 opt=minimize(fun,x0,jac=True,method='L-BFGS-B',bounds=bounds,options={'maxiter':1000,'ftol':1e-10,'gtol':1e-5});w=opt.x.copy();h=approx_derivative(lambda v:fun(v)[1],w,method='2-point');cov=np.linalg.pinv((h+h.T)*.5,rcond=1e-10);w[:k]=T@w[:k];se=np.sqrt(np.maximum(np.diag(T@cov[:k,:k]@T.T),1e-30));wald=w[:k]/se;score=X[:,cols]@w[:k];order=np.argsort(-score,kind='stable');tiers=[]
 for j in range(5,0,-1):
  pos=y>=j;n=int(pos.sum());hits=int(pos[order[:n]].sum());gap=float(score[pos].min()-score[~pos].max());tiers.append(dict(level=levels[j],n=n,hits=hits,gap=gap,exact=gap>0))
 return dict(k=k,features=ns,aic=float(2*(k+m+opt.fun)),nll=float(opt.fun),success=bool(opt.success),iterations=int(opt.nit),wald=wald.tolist(),tiers=tiers,weights=w[:k].tolist()),w,score
out=[];best=None;prev=None;cols=list(range(len(names)))
with threadpool_limits(limits=1):
 while len(cols)>=len(mandatory):
  r,w,score=fit(cols,prev);prev=(cols.copy(),w.copy());eligible=[i for i,c in enumerate(cols) if names[c] not in mandatory];remove=min(eligible,key=lambda i:abs(r['wald'][i])) if eligible else None;r['next_removed']=names[cols[remove]] if remove is not None else None;out.append(r)
  print(f"k={r['k']} AIC={r['aic']:.6f} success={r['success']} next={r['next_removed']}",flush=True)
  if r['success'] and (best is None or r['aic']<best['aic']):
   best=r;np.savez_compressed(p/'v14_provisional_aic_best.npz',names=np.array(r['features']),weights=w[:len(cols)],mean=mean[cols],std=std[cols],thresholds=np.r_[w[len(cols)],w[len(cols)]+np.cumsum(np.exp(w[len(cols)+1:]))],score=score)
  (p/'v14_provisional_aic_path.json').write_text(json.dumps({'provisional':True,'limitations':['23 base features only; no visibility descriptors','Unverified and incomplete teacher labels','Wald backward path, not exhaustive subset search','P/I retained and nonnegative; other coefficients unconstrained','Ordinal surrogate, not deployed RBF model'],'path':out,'best':best},indent=2,ensure_ascii=False))
  if remove is None:break
  cols.pop(remove)
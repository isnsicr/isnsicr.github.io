import numpy as np,json,hashlib,sqlite3
from pathlib import Path
from scipy.optimize import minimize
from scipy.optimize._numdiff import approx_derivative
from scipy.special import expit,log_expit
from threadpoolctl import threadpool_limits

def fit(X,y,cols):
 # Each interior log probability = log sigmoid(upper) + log sigmoid(-lower)
 # + log(1-exp(-gap)). Use the analytic observed information for Newton and Wald.
 N=len(y); k=len(cols)
 init=np.cumsum(np.bincount(y,minlength=6))[:-1]/N
 w=np.r_[np.zeros(k),np.log(init/(1-init))]
 hi=np.flatnonzero(y<5);lo=np.flatnonzero(y>0)
 ix=np.r_[hi,lo];sign=np.r_[np.ones(len(hi)),-np.ones(len(lo))]
 Z=np.empty((len(ix),k+5))
 Z[:,:k]=-X[ix[:,None],cols]*sign[:,None]
 Z[:,k:]=np.eye(5)[np.r_[y[hi],y[lo]-1]]*sign[:,None]
 D=np.diff(np.eye(k+5)[k:],axis=0)
 counts=np.bincount(y)[1:5]
 def ll(w):
  gaps=D@w
  if gaps.min()<=0:return -np.inf
  return log_expit(Z@w).sum()+counts@np.log(-np.expm1(-gaps))
 for it in range(60):
  margin=Z@w
  p=expit(-margin)
  z=1/np.expm1(D@w)
  grad=Z.T@p+D.T@(counts*z)
  h=Z.T@(Z*(p*(1-p))[:,None])+D.T@(D*(counts*z*(1+z))[:,None])
  step=np.linalg.solve(h,grad)
  if grad@step<1e-8:break
  t=1.;value=ll(w)
  while ll(w+t*step)<value+.01*t*(grad@step) and t>1e-9:t*=.5
  w+=t*step
 cov=np.linalg.inv(h)
 wald=w[:k]/np.sqrt(np.diag(cov)[:k])
 val=ll(w)
 return dict(cols=cols,success=bool(grad@step<1e-7),parameters=k+5,logL=float(val),aic=float(2*(k+5-val)),wald=wald.tolist(),weights=w.tolist(),iterations=it+1)

def load():
 f=Path('features_L_sensitivity.npz');t=Path('adopted.json')
 truth=json.loads(t.read_text())
 if truth.get('policy')!='provisional-identities' or truth['items']!=501 or len(truth['T'][3])+truth['unassigned']!=501:raise ValueError('Teacher review incomplete')
 data=np.load(f)
 ids=data['id'];S=list(map(set,truth['S']))
 assert len(S)==5 and len(set(ids))==len(ids)==103536 and all(a<b for a,b in zip(S,S[1:])) and S[-1]<set(ids)
 y=sum(np.isin(ids,list(s)).astype(int) for s in S)
 X=data['X']
 assert X.shape==(103536,26) and np.isfinite(X).all() and X.std(0).min()>0
 key=hashlib.sha256(f.read_bytes()+t.read_bytes()+Path(__file__).read_bytes()).hexdigest()
 return X,y,data['names'],ids,key

def worker(cols):
 return fit(*shared,cols)
def search(X,y,db):
 import multiprocessing as mp,time
 global shared
 shared=X,y
 started=time.monotonic()
 pool=mp.get_context('fork').Pool(5)
 db.execute('create table if not exists history(subset text primary key,record text)')
 allcols=set(range(X.shape[1]))
 results={}
 def visit(c):
  cols=sorted(c);key=json.dumps(cols)
  if key in results:return results[key]
  row=db.execute('select record from history where subset=?',(key,)).fetchone()
  if row:r=json.loads(row[0])
  else:
   r=fit(X,y,cols)
   with db:db.execute('insert into history values(?,?)',(key,json.dumps(r,allow_nan=False)))
  results[key]=r
  if not r['success']:raise RuntimeError(key)
  return r
 path=[]
 c=allcols.copy()
 while c:
  r=visit(c);path.append(r)
  c.remove(r['cols'][np.argmin(np.abs(r['wald']))])
 best=min(path,key=lambda r:r['aic'])
 for start in [best,path[len(path)//2],path[0]]:
  r=start
  for step in range(3):
   cur=set(r['cols']);other=allcols-cur
   candidates=[cur|{j} for j in other]+[cur-{i} for i in cur if len(cur)>1]
   candidates.extend((cur-{i})|{j} for i in cur for j in other)
   pending=[sorted(c) for c in candidates if not db.execute('select 1 from history where subset=?',(json.dumps(sorted(c)),)).fetchone()]
   for n,item in enumerate(pool.imap_unordered(worker,pending),1):
    with db:db.execute('insert or ignore into history values(?,?)',(json.dumps(item['cols']),json.dumps(item,allow_nan=False)))
    if n%10==0:print(step,n,len(pending),round(100*n/len(pending),1),db.execute('select count(*) from history').fetchone()[0],time.monotonic()-started,flush=True)
   new=min([r]+[visit(c) for c in candidates],key=lambda s:s['aic'])
   if new==r:break
   r=new
 pool.close();pool.join()
 return sorted(results.values(),key=lambda s:s['aic'])

if __name__=='__main__':
 X,y,names,ids,key=load()
 with threadpool_limits(limits=1):
  result=search((X-X.mean(0))/X.std(0),y,sqlite3.connect('aic-'+key+'.db'))
 Path('aic.json').write_text(json.dumps(dict(key=key,names=names.tolist(),history=result)))

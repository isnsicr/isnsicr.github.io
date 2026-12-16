import numpy as np, json, time, hashlib, sqlite3, sys
from pathlib import Path
from numba import njit,prange
from scipy.spatial import cKDTree
R=6371000.
N=32768
files=[Path(x) for x in ['extended.npy','../japan_land_z7.npy','../v14_inputs/old-all-summits.json',__file__,'../uv.lock']]
key=hashlib.sha256(b''.join(hashlib.sha256(f.read_bytes()).digest() for f in files)).hexdigest()
g=np.load(files[0],mmap_mode='r')
y,x=np.nonzero(np.load(files[1]))
phi=lambda y:np.arctan(np.sinh(np.pi*(1-2*(y+45*256)/N)))
lat=phi(y+.5)
lon=(2*(x+107*256+.5)/N-1)*np.pi
area=(R/1000)**2*(2*np.pi/N)*(np.sin(phi(y))-np.sin(phi(y+1)))
land=np.column_stack([lat,lon,g[y+1024,x+1024],area])
def xyz(p,l):return np.stack([np.cos(p)*np.cos(l),np.cos(p)*np.sin(l),np.sin(p)],axis=-1)
tree=cKDTree(xyz(lat,lon))
rows=json.loads(files[2].read_text())
peaks=np.array([r[:3] for r in rows])
peaks[:,:2]=np.radians(peaks[:,:2])
assert len(peaks)==len(set(map(tuple,peaks[:,:2])))==103536
@njit
def one(peak,G,L,idx,naz,step,sd,cd):
 p,l,H=peak
 sp,cp=np.sin(p),np.cos(p)
 limit=np.sqrt(2*R*H)
 count=int(limit/step)+1
 profile=np.empty((naz,count))
 horizon=np.empty_like(profile)
 total=0.
 for a in range(naz):
  ang=a*2*np.pi/naz
  ca,sa=np.cos(ang),np.sin(ang)
  top=-1e20
  for i in range(len(sd)):
   d=(i+1)*step
   if d>limit+step and top>(9000-H)/d-d/(2*R):break
   s=sp*cd[i]+cp*sd[i]*ca
   xx=(l+np.arctan2(sa*sd[i],cp*cd[i]-sp*sd[i]*ca)+np.pi)*N/(2*np.pi)-103*256-.5
   yy=(np.pi-np.arctanh(s))*N/(2*np.pi)-41*256-.5
   u,v=int(xx),int(yy)
   if not (0<=u<G.shape[1]-1 and 0<=v<G.shape[0]-1):return np.nan,np.nan,np.nan
   b,c=xx-u,yy-v
   z=(1-c)*((1-b)*G[v,u]+b*G[v,u+1])+c*((1-b)*G[v+1,u]+b*G[v+1,u+1])
   if not np.isfinite(z):return np.nan,np.nan,np.nan
   slope=(z-H)/d-d/(2*R)
   if slope>=top:
    total+=sd[i]
    top=slope
   if i<count:
    profile[a,i]=z
    horizon[a,i]=top
 J=A=0.
 for k in idx:
  q,t,Z,w=L[k]
  dl=t-l
  d=2*R*np.arcsin(np.sqrt(np.sin((q-p)/2)**2+cp*np.cos(q)*np.sin(dl/2)**2))
  h=H-Z-d*d/(2*R)
  if h<=0 or d==0:continue
  ang=np.arctan2(np.sin(dl)*np.cos(q),cp*np.sin(q)-sp*np.cos(q)*np.cos(dl))
  a=int(np.rint(ang*naz/(2*np.pi)))%naz
  n=int(np.floor((d-500)/step))
  if n>0 and (Z-H)/d-d/(2*R)<horizon[a,n-1]:continue
  obstruction=0.
  for i in range(n):
   dist=d-(i+1)*step
   obstruction=max(obstruction,(profile[a,i]-Z)/dist-dist/(2*R))
  j=h*(h/np.hypot(h,d)-obstruction/np.hypot(1.,obstruction))
  if j>0:
   J+=w*j
   A+=w
 # Spherical annuli centered on each sample plus inner disk
 return J,A,(total*2*np.pi/naz*2*np.sin(step/(2*R))+4*np.pi*np.sin(step/(4*R))**2)*(R/1000)**2
@njit(parallel=True)
def batch(P,G,L,idx,off,naz,step,sd,cd):
 out=np.empty((len(P),3))
 for i in prange(len(P)):
  out[i]=one(P[i],G,L,idx[off[i]:off[i+1]],naz,step,sd,cd)
 return out
def run(ids,naz=720,step=500):
 P=peaks[ids]
 lim=np.sqrt(2*R*P[:,2])
 obs=tree.query_ball_point(xyz(*P[:,:2].T),2*np.sin(lim/(2*R)),return_sorted=False)
 off=np.cumsum([0]+list(map(len,obs)))
 ds=np.arange(step,lim.max()+np.sqrt(2*R*9000)+step,step)/R
 return batch(P,g,land,np.concatenate(obs).astype(np.int64),off,naz,step,np.sin(ds),np.cos(ds))
if __name__=='__main__':
 ids=[0,16,64,65,848,61795,932]
 run([848])
 start=time.monotonic()
 if 'national' not in sys.argv:
  base=run(ids)
  print('seconds',time.monotonic()-start)
  fine=run(ids,1440,250)
  print(np.column_stack([ids,base,fine,(base-fine)/np.maximum(fine,1)]))
  np.savetxt('pilot.csv',np.column_stack([ids,base,fine]),delimiter=',',header='id,J,A,G,Jfine,Afine,Gfine')
  sys.exit()
 db=sqlite3.connect('visibility.db')
 db.execute('create table if not exists result(hash text,id integer,j real,a real,g real,primary key(hash,id))')
 done={i for i, in db.execute('select id from result where hash=?',(key,))}
 todo=sorted(set(range(len(rows)))-done)
 print(key,len(todo),flush=True)
 errors=0
 for i in range(0,len(todo),64):
  ids=todo[i:i+64]
  with db:
   for k,v in zip(ids,run(ids)):
    if np.isfinite(v).all() and min(v)>=0:
     db.execute('insert into result values(?,?,?,?,?)',(key,k,*v))
    else:
     errors+=1
     print('error',k)
  n=i+len(ids)
  elapsed=time.monotonic()-start
  print(f'{len(done)+n-errors} {(len(done)+n-errors)/len(rows):.3%} {n/elapsed:.2f}/s {errors=} {elapsed=:.1f}',flush=True)

from pathlib import Path
import numpy as np,json,zipfile,io,math,urllib.request,concurrent.futures
from PIL import Image
root=Path('../v14_inputs')
peaks=np.array([r[:3] for r in json.loads((root/'old-all-summits.json').read_text())])
z=zipfile.ZipFile('../data/japan_dem_cache/terrarium_z7.zip')
keys={(int(f.split('/')[-2]),int(Path(f).stem)):f for f in z.namelist() if f.endswith('.png')}
assert set(keys)=={(x,y) for x in range(107,117) for y in range(45,56)}
def decode(b):
 a=np.asarray(Image.open(io.BytesIO(b)).convert('RGB'),np.float32)
 assert a.shape==(256,256,3)
 return a[:,:,0]*256+a[:,:,1]+a[:,:,2]/256-32768
raw=np.block([[decode(z.read(keys[x,y])) for x in range(107,117)] for y in range(45,56)])
np.save('decoded_z7.npy',raw)
m=np.load('../japan_land_z7.npy')
assert m.dtype==bool and raw.shape==m.shape==(2816,2560)
p=np.tanh(np.pi*(1-2*(45*256+np.arange(2817))/32768))
print(raw.shape,raw.min(),raw.max(),m.sum(),-6371**2*2*np.pi/32768*np.diff(p)@m.sum(1),flush=True)
lat,lon,h=peaks.T
r=np.degrees((np.sqrt(2*6371000*h)+np.sqrt(2*6371000*9000)+3000)/6371000)
dy=lambda a:np.floor(64*(1-np.arcsinh(np.tan(np.radians(a)))/np.pi)).astype(int)
dx=lambda a:np.floor((a+180)*128/360).astype(int)
dr=r/np.cos(np.radians(lat+r))
need=set(keys)
for a,b,c,d in set(zip(dx(lon-dr),dx(lon+dr),dy(lat+r),dy(lat-r))):
 need.update((x,y) for x in range(a,b+1) for y in range(c,d+1))
Path('extra').mkdir(exist_ok=True)
def tile(k):
 x,y=k
 if k in keys:return raw[(y-45)*256:(y-44)*256,(x-107)*256:(x-106)*256]
 f=Path(f'extra/{x}-{y}.png')
 if not f.exists():
  for host in ['s3.amazonaws.com/elevation-tiles-prod','elevation-tiles-prod.s3.amazonaws.com']*2:
   try:
    b=urllib.request.urlopen(f'https://{host}/terrarium/7/{x}/{y}.png',timeout=20).read()
    decode(b);f.write_bytes(b);break
   except Exception as e:print(k,e,flush=True)
 return decode(f.read_bytes())
print(len(need)-110,'extra',flush=True)
g=np.full((20*256,20*256),np.nan,np.float32)
with concurrent.futures.ThreadPoolExecutor(6) as pool:
 for (x,y),t in zip(sorted(need),pool.map(tile,sorted(need))):
  i,j=(y-41)*256,(x-103)*256
  assert i>=0 and j>=0 and t.max()<9000
  g[i:i+256,j:j+256]=np.maximum(t,0)
np.save('extended.npy',g)

from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from numba import njit
P=Path(__file__).resolve().parent
R=6371000.; STEP=500.; DA=.5
meta=json.loads((P/'sea_dem7_uploaded.json').read_text())
mask=np.load(P/'japan_land_z7.npy',allow_pickle=False)
raw=np.load(P/'sea_dem7_uploaded.npy',allow_pickle=False)
assert mask.dtype==bool and mask.shape==raw.shape==tuple(meta['shape'])
terrain=np.maximum(raw,0)
n=256*2**meta['zoom']; x0=256*meta['x_min']; y0=256*meta['y_min']
y,x=np.nonzero(mask)
lat=np.arctan(np.sinh(np.pi*(1-2*(y+y0+.5)/n)))
lon=(2*(x+x0+.5)/n-1)*np.pi
phi=lambda v:np.arctan(np.sinh(np.pi*(1-2*v/n)))
area=(R/1000)**2*(2*np.pi/n)*(np.sin(phi(y+y0))-np.sin(phi(y+y0+1)))
obs_h=terrain[y,x]
def xyz(p,l):return np.stack([np.cos(p)*np.cos(l),np.cos(p)*np.sin(l),np.sin(p)],axis=-1)
tree=cKDTree(xyz(lat,lon))
def elev(p,l):
    yy=(1-np.arcsinh(np.tan(p))/np.pi)*n/2-y0-.5
    xx=(l/np.pi+1)*n/2-x0-.5
    return map_coordinates(terrain,[yy,xx],order=1,mode='constant',cval=np.nan)
@njit
def corrected(eh,ai,di,dd,hh,height,visible):
    out=np.zeros(len(dd))
    for k in range(len(dd)):
        if not visible[k]:continue
        d=dd[k]; h=height[k]; b=0.
        for i in range(di[k]+1):
            t=d-(i+1)*STEP
            if t<=0:continue
            s=(eh[ai[k],i]-hh[k]-t*t/(2*R))/t
            if s>b:b=s
        out[k]=h*max(0.,h/np.hypot(h,d)-b/np.hypot(1.,b))
    return out
az=np.radians(np.arange(0,360,DA))[:,None]
def calc(lat0,lon0,H):
    p,l=np.radians([lat0,lon0]);maxd=np.sqrt(2*R*H)
    idx=np.array(tree.query_ball_point(xyz(p,l),2*np.sin(maxd/(2*R))),dtype=int)
    pp,ll,hh=lat[idx],lon[idx],obs_h[idx]; dl=ll-l
    dd=2*R*np.arcsin(np.sqrt(np.clip(np.sin((pp-p)/2)**2+np.cos(p)*np.cos(pp)*np.sin(dl/2)**2,0,1)))
    height=H-hh-dd**2/(2*R)
    ai=np.rint(np.mod(np.degrees(np.arctan2(np.sin(dl)*np.cos(pp),np.cos(p)*np.sin(pp)-np.sin(p)*np.cos(pp)*np.cos(dl))),360)/DA).astype(int)%len(az)
    d=np.arange(STEP,maxd+STEP,STEP)[None,:]; delta=d/R
    plat=np.arcsin(np.sin(p)*np.cos(delta)+np.cos(p)*np.sin(delta)*np.cos(az))
    plon=l+np.arctan2(np.sin(az)*np.sin(delta)*np.cos(p),np.cos(delta)-np.sin(p)*np.sin(plat))
    eh=elev(plat,plon)
    if not np.isfinite(eh).all():raise ValueError('Ray leaves DEM coverage')
    horizon=np.maximum.accumulate((eh-H)/d-d/(2*R),axis=1)
    di=np.floor((dd-STEP)/STEP).astype(int)-1
    obstruction=np.where(di>=0,horizon[ai,np.clip(di,0,horizon.shape[1]-1)],-np.inf)
    obs=(hh-H)/np.maximum(dd,1)-dd/(2*R)
    visible=(height>0)&(obs>=obstruction-1e-7)
    j=corrected(eh,ai,di,dd,hh,height,visible)
    return float(area[idx]@j),float(area[idx][j>0].sum())
if __name__=='__main__':
    sample=pd.read_csv(P/'v14_inputs/ai_n_jut_sample_features.csv').sort_values('H',ascending=False).reset_index(drop=True)
    # Stratified by elevation, not a random or population-weighted test.
    ids=[0,1,2,10,50,100,250,500,1000,2000,3000,4000]
    out=[]
    for _,r in sample.iloc[ids].iterrows():
        j,a=calc(r.lat,r.lon,r.H)
        out.append(dict(latitude=r.lat,longitude=r.lon,elevation_m=r.H,old_jut=r.area_jut,new_jut=j,new_avis_km2=a,relative_error=(j/r.area_jut-1) if r.area_jut>0 else np.nan))
        print(out[-1],flush=True)
    pd.DataFrame(out).to_csv(P/'v14_mask_pilot.csv',index=False)
    print('mask area',area.sum())
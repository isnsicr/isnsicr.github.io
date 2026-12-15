from pathlib import Path
import argparse, multiprocessing as mp, time, csv
import numpy as np
import pandas as pd
from test_v14_land_mask import calc
P=Path(__file__).resolve().parent

def work(item):
    i,lat,lon,h=item
    try:
        j,a=calc(lat,lon,h)
        return i,j,a,''
    except Exception as e:
        return i,np.nan,np.nan,str(e)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=4);ap.add_argument('--limit',type=int,default=0);args=ap.parse_args()
    d=pd.read_csv(P/'v14_national_labels_rechecked.csv')
    path=P/'v14_domestic_checkpoint.csv'
    if path.exists():
        done=pd.read_csv(path); completed=set(done.loc[done.error.isna(),'row_id'])
    else:
        path.write_text('row_id,Jut_area,A_vis,error\n');completed=set()
    d=d.sort_values(['provisional_v14_level','row_id'],ascending=[True,True]);d=pd.concat([d[d.provisional_v14_level>0],d[d.provisional_v14_level==0]]);d=d[~d.row_id.isin(completed)]
    if args.limit:d=d.iloc[:args.limit]
    items=list(d[['row_id','latitude','longitude','elevation_m']].itertuples(index=False,name=None))
    if not items:return
    calc(items[0][1],items[0][2],items[0][3]);start=time.monotonic()
    with mp.get_context('fork').Pool(args.workers) as pool, path.open('a',newline='') as f:
        w=csv.writer(f)
        for n,row in enumerate(pool.imap_unordered(work,items,chunksize=8),1):
            w.writerow(row)
            if n%100==0: f.flush();print(f'{n}/{len(items)}  elapsed={time.monotonic()-start:.1f}',flush=True)
    print('finished',flush=True)
if __name__=='__main__': main()
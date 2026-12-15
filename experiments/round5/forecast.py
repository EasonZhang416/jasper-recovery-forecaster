"""Pooled versus severity/stage-shrunk gap closure. Calibration uses disjoint historical blocks."""
import hashlib
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from common import *
def bucket(f,b):
    return int.from_bytes(hashlib.sha256(f'{f}/{b}'.encode()).digest()[:4],'big')%5
def gains(rows):
    x=(rows.pre-rows.prev).to_numpy();y=(rows.obs-rows.prev).to_numpy()
    return np.clip(x@y/max(1e-12,x@x),0,1)
def fit(rows):
    pool=gains(rows);coeff={}
    for (s,v),g in rows.groupby(['stage','sev']):
        # Shrink by count of independent fire-blocks, not number of cells.
        n=g[['fire',GROUP]].drop_duplicates().shape[0]
        coeff[(s,v)]=(n*gains(g)+10*pool)/(n+10)
    return pool,coeff,rows.assign(delta=rows.obs-rows.prev).groupby('stage').delta.median().to_dict()
def path(fit_obj,prev,pre,sev,start,h,method):
    pool,coef,med=fit_obj;cur=np.asarray(prev,float).copy()
    for st in range(start+1,start+h+1):
        if method=='persistence':break
        if method=='stage':cur+=med.get(st,med[max(med)])
        else:
            k=pool if method=='pooled' else np.array([coef.get((st,v),pool) for v in sev])
            cur+=k*(pre-cur)
    return np.clip(cur,-.2,1)
def main():
    fires={f:data(f) for f in ['jasper','chetamon']};burn={'jasper':2024,'chetamon':2022};trans=[]
    for f,d in fires.items():
        base=burn[f];d['ndvi_'+str(base)]=d.post
        for year in range(base+1,2027):
            trans.append(d.assign(fire=f,year=year,stage=year-base,prev=d[f'ndvi_{year-1}'],obs=d[f'ndvi_{year}'])[['fire','year','stage','prev','obs','pre','sev',GROUP,'cell_id']])
    allr=pd.concat(trans).dropna().reset_index(drop=True)
    allr['cal']=[bucket(f,b)==0 for f,b in zip(allr.fire,allr[GROUP])]
    for_out=[];paired=[]
    for f,origin,end in [('jasper',2024,2026),('jasper',2025,2026),('chetamon',2023,2026),('chetamon',2024,2026)]:
        d=fires[f]; d=d[d[f'ndvi_{origin}'].notna()].reset_index(drop=True)
        eligible=allr[allr.year<=origin]
        splits=GroupKFold(5).split(d,groups=d[GROUP]) if (eligible.fire==f).any() else [(None,np.arange(len(d)))]
        rec=[]
        for _,te in splits:
            train=eligible[~((eligible.fire==f)&eligible[GROUP].isin(d.iloc[te][GROUP]))]
            full=fit(train); proper=fit(train[~train.cal]); single=d.iloc[te]; stage=origin-burn[f]
            for yr in range(origin+1,end+1):
                H=yr-origin
                def sim(model,d0,cy,key):
                    def p(m):return path(model,d0[f'ndvi_{cy}'],d0.pre,d0.sev,stage,H,m)
                    return .5*(p('stage')+p('shrunk')) if key=='blend' else p(key)
                # Reserve entire historical fire-blocks. Calibrate only on elapsed paths of identical stage and horizon.
                samples=[]
                for cf,cd in fires.items():
                    cy=burn[cf]+stage
                    if cy+H>origin:continue
                    ids=np.array([bucket(cf,b)==0 for b in cd[GROUP]])
                    if cf==f:ids&=~cd[GROUP].isin(single[GROUP]).to_numpy()
                    cv=cd[ids]
                    if len(cv):
                        samples.append(pd.DataFrame(dict(r=cv[f'ndvi_{cy+H}']-sim(proper,cv,cy,'blend'),sev=cv.sev,gap=cv.pre-cv[f'ndvi_{cy}'],block=cv[GROUP])).dropna())
                obs=single[f'ndvi_{yr}'].to_numpy()
                ref=obs-sim(full,single,origin,'stage')
                for method in ['stage','shrunk','pooled','blend','persistence','hist','severity','gap_local']:
                    cal=method in ['hist','severity','gap_local']
                    pred=sim(proper,single,origin,'blend') if cal else sim(full,single,origin,method)
                    lo=np.full(len(pred),np.nan);hi=lo.copy()
                    if cal and samples:
                        a=pd.concat(samples);gap=single.pre-single[f'ndvi_{origin}']
                        strata=single.sev if method=='severity' else (gap/.1).round() if method=='gap_local' else single.sev*0
                        for v in strata.unique():
                            g=a[a.sev==v] if method=='severity' else a[abs(a.gap-.1*v)<=.1] if method=='gap_local' else a
                            if g.block.nunique()<5 or len(g)<100:g=a
                            b=np.sort(g.r);N=len(b)
                            if N<10:continue
                            lo[strata==v]=b[int(.1*(N+1))-1];hi[strata==v]=b[int(np.ceil(.9*(N+1)))-1]
                    err=obs-pred
                    cvg=np.where(np.isfinite(err+lo),(err>=lo)&(err<=hi),np.nan)
                    loss=hi-lo+10*np.maximum(lo-err,0)+10*np.maximum(err-hi,0)
                    rec.append(pd.DataFrame(dict(h=H,method=method,block=single[GROUP],err=err,delta=abs(err)-abs(ref),covered=cvg,width=hi-lo,score=loss)))
        t=pd.concat(rec).dropna(subset=['err'])
        for (h,m),g in t.groupby(['h','method']):
            a=g.groupby('block').delta.agg(['sum','count'])
            ids=np.random.default_rng(42).integers(0,len(a),(2000,len(a)))
            boot=a['sum'].values[ids].sum(1)/a['count'].values[ids].sum(1)
            for_out.append(dict(fire=f,origin=origin,h=h,method=m,n=len(g),mae=g.err.abs().mean(),vs_stage=g.delta.mean(),lo=np.quantile(boot,.025),hi=np.quantile(boot,.975),covered=g.covered.mean(),width=g.width.mean(),interval_score=g.score.mean()))
    pd.DataFrame(for_out).to_csv(OUT/'forecast.csv',index=False)
if __name__=='__main__':main()

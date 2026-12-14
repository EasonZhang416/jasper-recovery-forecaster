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
                for method in ['stage','persistence','pooled','shrunk']:
                    pred=path(full,single[f'ndvi_{origin}'],single.pre,single.sev,stage,H,method)
                    obs=single[f'ndvi_{yr}'].to_numpy()
                    rec.append(pd.DataFrame(dict(h=H,method=method,sev=single.sev,block=single[GROUP],err=obs-pred,covered=np.nan,width=np.nan,interval_score=np.nan)))
                residuals=[]
                for cf,cd in fires.items():
                    cy=burn[cf]+stage
                    if cy+H>origin or f'ndvi_{cy+H}' not in cd:continue
                    mask=np.array([bucket(cf,b)==0 for b in cd[GROUP]])
                    if cf==f:mask&=~cd[GROUP].isin(single[GROUP]).to_numpy()
                    cv=cd[mask]
                    if len(cv):
                        r=cv[f'ndvi_{cy+H}']-path(proper,cv[f'ndvi_{cy}'],cv.pre,cv.sev,stage,H,'shrunk');residuals.extend(r.dropna())
                pred=path(proper,single[f'ndvi_{origin}'],single.pre,single.sev,stage,H,'shrunk')
                err=single[f'ndvi_{yr}'].to_numpy()-pred
                lo,hi=np.quantile(residuals,[.1,.9]) if residuals else (np.nan,np.nan)
                covered=np.where(np.isfinite(err)&np.isfinite(lo),(lo<=err)&(err<=hi),np.nan)
                interval_score=hi-lo+10*np.maximum(lo-err,0)+10*np.maximum(err-hi,0)
                rec.append(pd.DataFrame(dict(h=H,method='shrunk_cal',sev=single.sev,block=single[GROUP],err=err,covered=covered,width=hi-lo,interval_score=interval_score)))
        tab=pd.concat(rec).dropna(subset=['err']);tab=pd.concat([tab,tab.assign(sev=-1)])
        overall=tab[tab.sev==-1].reset_index(names='cell_position')
        by_cell=overall.pivot(index=['h','block','cell_position'],columns='method',values='err').abs()
        rng=np.random.default_rng(42)
        for horizon,group in by_cell.groupby(level='h'):
            for method in ['pooled','shrunk']:
                delta=(group[method]-group['stage']).groupby(level='block').agg(['sum','size'])
                draws=rng.integers(0,len(delta),(2000,len(delta)))
                sampled=delta['sum'].to_numpy()[draws].sum(axis=1)/delta['size'].to_numpy()[draws].sum(axis=1)
                paired.append(dict(fire=f,origin=origin,h=horizon,method=method,reference='stage',mae_difference=delta['sum'].sum()/delta['size'].sum(),lo=np.quantile(sampled,.025),hi=np.quantile(sampled,.975)))
        for (h,method,sev),g in tab.groupby(['h','method','sev']):
            for_out.append(dict(fire=f,origin=origin,h=h,method=method,sev=sev,n=len(g),mae=g.err.abs().mean(),rmse=np.sqrt((g.err**2).mean()),bias=g.err.mean(),coverage=g.covered.mean(),width=g.width.mean(),interval_score=g.interval_score.mean()))
    pd.DataFrame(paired).to_csv(OUT/'forecast_paired.csv',index=False)
    pd.DataFrame(for_out).to_csv(OUT/'forecast.csv',index=False)
if __name__=='__main__':main()


"""Exploratory patch-level decision comparisons. Select on issue features; join outcomes by ID."""
import sys
import numpy as np
import pandas as pd
from scipy.ndimage import label as components,generate_binary_structure
from scipy.spatial.distance import cdist
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from common import *
sys.path.insert(0,str(REPO))
from pipeline.priority import road_distance
FACTORS=['burn','pre','post','year1','gap1','gain1','heat','seed','elevation_m','slope_deg']
def prepare(f):
    d=data(f);d['gap1']=d.pre-d.year1;d['gain1']=d.year1-d.post
    return d.dropna(subset=['year1','sev']).reset_index(drop=True)
def fit(d):
    a=d.dropna(subset=['deficit']); y=label(a,'deficit',cuts(a,'deficit'))
    return make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=.2,max_iter=1000)).fit(a[FACTORS],y)
def patch_features(d,conn,prob):
    x=((d.x_utm-d.x_utm.min())/100).round().to_numpy(int);y=((d.y_utm-d.y_utm.min())/100).round().to_numpy(int)
    green=(d.year1>=d.year1.groupby(d.sev).transform('quantile',q=.75)).to_numpy()
    grid=np.zeros((y.max()+1,x.max()+1),bool);grid[y[green],x[green]]=1
    ids=components(grid,generate_binary_structure(2,1 if conn==4 else 2))[0][y,x]
    sub=d.loc[green].copy();sub['patch']=ids[green];sub['transport']=prob[green]
    sub['heuristic']=sub[['heat','seed','burn']].rank(pct=True).mean(axis=1)
    rows=[]; members=[]
    for _,g in sub.groupby('patch'):
        xy=g[['x_utm','y_utm']].values
        ds=np.concatenate([cdist(chunk,xy).sum(axis=1) for chunk in np.array_split(xy,max(1,int(np.ceil(len(g)/100))))])
        v=g.iloc[np.lexsort((g.cell_id,ds))[0]]
        rows.append(dict(id=int(v.cell_id),x=v.x_utm,y=v.y_utm,n=len(g),road=v.road,lat=v.lat,burn=g.burn.mean(),risk=g.heuristic.mean(),model=g.transport.mean(),gap=g.gap1.mean(),elev=g.elevation_m.mean(),green=g.year1.mean()))
        members.append(g.cell_id.to_numpy())
    p=pd.DataFrame(rows);p['published']=(2*p.risk+1-p.road.rank(pct=True))/3
    return p,members
def pick(p,score,k,spacing,represent=False):
    coords=p[['x','y']].values; valid=np.ones(len(p),bool);picked=[]
    Z=p[['burn','elev','green','gap']].rank(pct=True).to_numpy();sep=np.full(len(p),np.inf)
    for _ in range(k):
        if not valid.any():break
        merit=score if not represent or not picked else sep
        candidates=np.flatnonzero(valid);i=candidates[np.lexsort((p.id.values[candidates],-merit[candidates]))[0]]
        picked.append(i);valid&=np.linalg.norm(coords-coords[i],axis=1)>=spacing;valid[i]=False
        sep=np.minimum(sep,np.linalg.norm(Z-Z[i],axis=1))
    return np.array(picked,int)
def truth(d,p,members,key,good):
    good=d[good & d[key].notna()]
    hit=pd.Series(label(good,key,cuts(good,key)),index=good.cell_id)
    out=[]
    for med,ids in zip(p.id,members):
        z=hit.reindex(ids);ok=z.notna().sum()>=len(ids)/2
        out.append((z.mean() if ok else np.nan,hit.get(med,np.nan)))
    return np.array(out)
def main():
    fires={f:prepare(f) for f in ['jasper','chetamon']};res=[];demo=[];rng=np.random.default_rng(3104)
    for fire,d in fires.items():
        other='jasper' if fire=='chetamon' else 'chetamon';probs=fit(fires[other]).predict_proba(d[FACTORS])[:,1]
        d['road']=road_distance(d)[0]
        for conn in [4,8]:
            allp,allids=patch_features(d,conn,probs)
            for endpoint in (['deficit','deficit_2026_adj'] if fire=='chetamon' else ['deficit']):
                year=2026 if endpoint=='deficit_2026_adj' or fire=='jasper' else 2024
                yy=truth(d,allp,allids,endpoint,d['valid_px_'+str(year)]>=20)
                for min_area in [1,3]:
                    keep=allp.n>=min_area;p=allp[keep].reset_index(drop=True);out=yy[keep]
                    for spacing in [250,500,1000]:
                        for budget in [4,8,12]:
                            scores={'severity':p.burn,'heuristic':p.risk,'published':p.published,'crossfire_logit':p.model,'greenness_gap':p.gap,'representative':p.burn}
                            for method,s in scores.items():
                                sel=pick(p,s.to_numpy(),budget,spacing,method=='representative')
                                share=out[sel,0]; z=p.iloc[sel]
                                res.append(dict(fire=fire,year=year,connect=conn,area=min_area,spacing=spacing,k=budget,method=method,selected=len(sel),unverified=np.isnan(share).sum(),any_hits=np.sum(share>0),majority_hits=np.sum(share>.5),sum_share=np.nansum(share),medoid_hits=np.nansum(out[sel,1]),road_mean=z.road.mean(),candidate_count=len(p)))
                                if min_area==1 and conn==4 and spacing==500 and budget==8:
                                    demo.extend(dict(fire=fire,year=year,method=method,**rr.to_dict(),share=float(sh),point=float(pt)) for (_,rr),sh,pt in zip(z.iterrows(),share,out[sel,1]))
                            if (budget,spacing,min_area)==(8,500,1):
                                for draw in range(250):
                                    sel=pick(p,rng.random(len(p)),budget,spacing)
                                    q=out[sel,0];res.append(dict(fire=fire,year=year,connect=conn,area=min_area,spacing=spacing,k=budget,method='random',selected=len(sel),unverified=np.isnan(q).sum(),any_hits=sum(q>0),majority_hits=sum(q>.5),sum_share=np.nansum(q),medoid_hits=np.nansum(out[sel,1]),road_mean=p.iloc[sel].road.mean(),candidate_count=len(p)))
    pd.DataFrame(res).to_csv(OUT/'survey.csv',index=False);pd.DataFrame(demo).to_csv(OUT/'inspect_picks.csv',index=False)
if __name__=='__main__': main()


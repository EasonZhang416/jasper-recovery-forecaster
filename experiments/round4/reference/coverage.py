"""Separate decision objectives on Chetamon/Jasper development data, using 8 visits and 500 m spacing."""
import numpy as np,pandas as pd
from scipy.spatial.distance import cdist
from survey import prepare,fit,FACTORS,patch_features,truth,pick,road_distance,OUT
def facility(p,k,spacing):
    z=p[['burn','elev','green','gap']].rank(pct=True).to_numpy()
    xy=p[['x','y']].to_numpy();out=[];available=np.ones(len(p),bool)
    dist=cdist(z,z);nearest=np.full(len(p),np.max(dist)+1)
    for _ in range(k):
        candidates=np.flatnonzero(available)
        if not len(candidates):break
        reductions=(nearest[:,None]-np.minimum(nearest[:,None],dist[:,candidates])).mean(axis=0)
        index=candidates[np.lexsort((p.id.values[candidates],-reductions))[0]]
        out.append(index);nearest=np.minimum(nearest,dist[:,index]);available&=np.linalg.norm(xy-xy[index],axis=1)>=spacing
    return np.array(out,int)
def main():
    fires={f:prepare(f) for f in ['jasper','chetamon']};results=[]
    for fire,d in fires.items():
        other='jasper' if fire=='chetamon' else 'chetamon'
        probs=fit(fires[other]).predict_proba(d[FACTORS])[:,1]
        d['road']=road_distance(d)[0]
        p,ids=patch_features(d,4,probs);out=truth(d,p,ids,'deficit_2026_adj' if fire=='chetamon' else 'deficit',d.valid_px_2026>=20)
        z=p[['burn','elev','green','gap']].rank(pct=True).to_numpy(); entropy=p.model*(1-p.model)
        arms={'severity':pick(p,p.burn.to_numpy(),8,500),'uncertainty':pick(p,entropy.to_numpy(),8,500),
              'half_severity_half_uncertainty':pick(p,((p.burn.rank(pct=True)+entropy.rank(pct=True))/2).to_numpy(),8,500),
              'mean_coverage':facility(p,8,500),'maximin':pick(p,p.burn.to_numpy(),8,500,True)}
        for name,sel in arms.items():
            nearest=cdist(z,z[sel]).min(axis=1)
            results.append(dict(fire=fire,policy=name,selected=len(sel),majority_hits=int(np.sum(out[sel,0]>.5)),mean_nearest_covariate_distance=nearest.mean(),worst_distance=nearest.max(),mean_access_m=p.road.iloc[sel].mean()))
    pd.DataFrame(results).to_csv(OUT/'coverage.csv',index=False)
if __name__=='__main__':main()

"""Sample-SD heat coefficient and spatial-block sensitivity on continuous outcomes."""
import numpy as np,pandas as pd
from common import *
def estimate(d,target,cols,within=False):
    d=d.dropna(subset=cols+[target]);X=d[cols].copy();X=(X-X.mean())/X.std();y=d[target].to_numpy(copy=True)
    if within:
        X-=X.groupby(d[GROUP]).transform('mean');y-=d.groupby(GROUP)[target].transform('mean').to_numpy()
    X=np.column_stack([np.ones(len(d)),X]);groups=d[GROUP].to_numpy();A=[];v=[]
    for b in np.unique(groups):
        xx=X[groups==b]; yy=y[groups==b];A.append(xx.T@xx);v.append(xx.T@yy)
    A,v=np.array(A),np.array(v);rng=np.random.default_rng(42);samples=[]
    for _ in range(20):
        ix=rng.integers(0,len(A),(200,len(A)));samples.extend(np.linalg.solve(A[ix].sum(1),v[ix].sum(1)[:,:,None])[:,:,0])
    co=np.linalg.lstsq(X,y,rcond=None)[0]; limits=np.percentile(samples,[2.5,97.5],axis=0)
    return [(col,co[i],*limits[:,i],len(d)) for i,col in enumerate(cols,1)]
def main():
    d=data('jasper');d['logseed']=np.log1p(d.seed);h=(d.heat-d.heat.mean())/d.heat.std();d['heat_squared']=h*h;d['heat_moisture']=h*(d.gs_cmi_anom_2025_mm-d.gs_cmi_anom_2025_mm.mean())/d.gs_cmi_anom_2025_mm.std()
    ang=np.radians(d.aspect_deg);d['north']=np.cos(ang).fillna(0);d['east']=np.sin(ang).fillna(0)
    base=['pre','burn','elevation_m','slope_deg','topographic_wetness_index','logseed','scanfi2020_pine_share']
    qa=['clear_obs_2023','clear_obs_2024'];rows=[]
    for target in ['ratio','future_nbr','deficit']:
        for name,g,cols,within in [('basic',d,['heat']+base,False),('QA',d,['heat']+base+qa,False),('QA_within_block',d,['heat']+base+qa,True),('QA_nonnegative_trend',d[d.prefire_ndvi_trend_per_yr>=0],['heat']+base+qa,False),('QA_original_decline_rule',d[~d.prefire_declining],['heat']+base+qa,False),('nonlinear',d,['heat','heat_squared','heat_moisture','gs_cmi_anom_2025_mm']+base+qa,False),('direction',d,['north','east']+base+qa,True)]:
            for col,b,lo,hi,n in estimate(g.copy(),target,cols,within):
                if col in ['heat','logseed','heat_squared','heat_moisture','north','east']:rows.append(dict(target=target,model=name,term=col,effect=b,lo=lo,hi=hi,n=n))
    pd.DataFrame(rows).to_csv(OUT/'terrain.csv',index=False)
if __name__=='__main__':main()


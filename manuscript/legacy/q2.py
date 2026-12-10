# Legacy analysis script q2.py from 8 Dec 2026 (manuscript figures), copied unchanged except for the data path.
# Run: JASPER_LEGACY_DATA=<package>/data python -I manuscript/legacy/q2.py  (see manuscript/README.md)
import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
from sklearn.neighbors import NearestNeighbors
import os; D=os.environ['JASPER_LEGACY_DATA'].rstrip('/')+'/'  # round 3: was the fixed path '/mnt/project-files/jasper-data/'
d=pd.read_csv(D+'jasper_100m_forest_cells_analysis.csv')
d=d[d.severity_class_cfs!='Unburned or unchanged'].copy()
d['log_seed']=np.log1p(d.seed_source_dist_m)
X=['ndvi_2023','dnbr_x1000','heat_load_index','elevation_m','slope_deg','topographic_wetness_index','log_seed','scanfi2020_pine_share']
d=d.dropna(subset=X+['nbr_recovery_ratio_2026','deficit_2026_adj','gs_cmi_anom_2025_mm'])
print('n',len(d))
print(d[X+['gs_cmi_anom_2025_mm','gs_cmi_2025_mm']].corr().round(2).to_string())
Z=d[X].apply(lambda s:(s-s.mean())/s.std())
blocks=d.block_2km_merged.values; ub=np.unique(blocks); idx={b:np.where(blocks==b)[0] for b in ub}
rng=np.random.default_rng(42)
def fit(y,Zm): return sm.OLS(y,sm.add_constant(Zm)).fit()
def boot(y,Zm,B=1000):
    out=[]
    for _ in range(B):
        s=np.concatenate([idx[b] for b in rng.choice(ub,len(ub))])
        out.append(np.linalg.lstsq(np.c_[np.ones(len(s)),Zm.values[s]],y.values[s],rcond=None)[0][1:])
    return np.array(out)
def moran(res,k=8):
    xy=d[['x_utm','y_utm']].values; nn=NearestNeighbors(n_neighbors=k+1).fit(xy); _,ii=nn.kneighbors(xy)
    r=res-res.mean(); lag=r[ii[:,1:]].mean(1); return (r*lag).sum()/(r*r).sum()
for yname in ['nbr_recovery_ratio_2026','deficit_2026_adj']:
    y=d[yname]; m=fit(y,Z); b=boot(y,Z)
    t=pd.DataFrame({'beta_per_SD':m.params[1:],'ols_p':m.pvalues[1:],'boot_lo':np.percentile(b,2.5,0),'boot_hi':np.percentile(b,97.5,0)}).round(4)
    print('\n==',yname,'R2',round(m.rsquared,3),'adjR2',round(m.rsquared_adj,3),'AIC',round(m.aic,1),'Moran I resid',round(moran(m.resid.values),3)); print(t.to_string())
    # Q3 add CMI anomaly 2025
    Z3=Z.copy(); Z3['cmi_anom_2025']=(d.gs_cmi_anom_2025_mm-d.gs_cmi_anom_2025_mm.mean())/d.gs_cmi_anom_2025_mm.std()
    m3=fit(y,Z3); b3=boot(y,Z3,500)
    print('Q3 +CMI anom: adjR2',round(m3.rsquared_adj,3),'AIC',round(m3.aic,1),'dAIC',round(m3.aic-m.aic,1),'beta',round(m3.params['cmi_anom_2025'],4),'CI',np.percentile(b3[:,-1],[2.5,97.5]).round(4))
    # within-severity: add severity fixed effects check HLI
print('\nsd of predictors (for unit conversion):'); print(d[X+['gs_cmi_anom_2025_mm']].std().round(3).to_string())
# Aspect N vs S
print('\n== aspect')
for yname in ['nbr_recovery_ratio_2026','deficit_2026_adj','rebound_2026_adj']:
  print(yname, d.groupby('aspect_class')[yname].agg(['median','count']).round(3).to_dict())
  for sev in ['High','Extreme','All']:
    s=d if sev=='All' else d[d.severity_class_cfs==sev]
    n=s[s.aspect_class=='N'][yname]; so=s[s.aspect_class=='S'][yname]
    diff=n.median()-so.median()
    # block bootstrap of median difference
    bl=s.block_2km_merged.values; ubs=np.unique(bl); ix={b:np.where(bl==b)[0] for b in ubs}; a=s.aspect_class.values; yy=s[yname].values
    bd=[]
    for _ in range(1000):
        q=np.concatenate([ix[b] for b in rng.choice(ubs,len(ubs))]); aa=a[q]; v=yy[q]
        bd.append(np.median(v[aa=='N'])-np.median(v[aa=='S']))
    bd=np.array(bd); p=2*min((bd<=0).mean(),(bd>=0).mean())
    print(f'  {sev}: N {n.median():.3f} (n={len(n)}) S {so.median():.3f} (n={len(so)}) diff {diff:.3f} CI {np.percentile(bd,2.5):.3f}..{np.percentile(bd,97.5):.3f} boot p {p:.3f}; MWU p {stats.mannwhitneyu(n,so).pvalue:.2g}')

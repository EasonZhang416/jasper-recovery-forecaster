from pairs import *
import itertools
j=data('jasper').set_index('cell_id').join(pd.read_csv(OUT/'landsat_cells.csv.gz',index_col=0)).reset_index()
j['prior']=j[['nbr_'+str(y) for y in range(2019,2024)]].mean(axis=1)
j['LB']=1000*(j.rawnbr2023-j.rawnbr2024)
j['LR']=1000*(j.rawnbr2026-j.rawnbr2024)/j.LB.where(j.LB>100)
j['LG']=j.rawndvi2026-j.rawndvi2023
j['SG']=j.year2-j.pre
j['plac']=j.ndvi_2022-j.ndvi_2019
j['E']=j.ratio-j.LR
j['pre_diff']=j.nbrpre-j.rawnbr2023
j['burn_diff']=j.burn-j.LB
for names in itertools.product(*[sorted(a for a in j if a.startswith('raw_nbr_'+str(y))) for y in [2023,2024,2026]]):
    x,y,z=map(j.get,names)
    j['triplet_'+'_'.join(i[-4:] for i in names)]=(z-y)/(x-y).where(x-y>.1)
cal=dict(elevation_m=100,slope_deg=5)
l=dict(cal,rawndvi2023=.05,rawnbr2023=.05,LB=75)
dual=dict(l,pre=.05,nbrpre=.05,burn=75,clear_obs_2024=.5)
records=[]
for des,cs in [('S2',None),('Landsat',l),('dual',dual),('dual_start',dict(dual,rawnbr2024=.025,nbrpost=.025)),('balanced',dict(dual,plac=.01,prior=.05)),('dual_history',dict(dual,prior=.05,prefire_ndvi_trend_per_yr=.01))]:
    if cs:
        d=j[j.LB>100].copy()
        if des=='Landsat':d['severity_class_cfs']=pd.cut(d.LB,[100,270,440,660,np.inf],labels=False)
        z=optimal(d,cs)
    else:z=pd.read_csv(OUT/'pairs_history.csv')[['north_id','south_id','block']]
    q=j.set_index('cell_id')
    for key in ['LR','ratio','E','future_nbr','rawnbr2026','LG','SG','plac','burn_diff','pre_diff','LB','burn','nbrpost','rawnbr2024']+[a for a in q if a.startswith('triplet_')]:
        z[key]=z.north_id.map(q[key])-z.south_id.map(q[key])
        m=z.dropna(subset=[key])
        if len(m)<2:continue
        means=m.groupby('block')[key].mean()
        bi=np.random.default_rng(42).choice(means,(2000,len(means))).mean(1)
        records.append(dict(design=des,endpoint=key,equal_area=means.mean(),b_lo=np.quantile(bi,.025),b_hi=np.quantile(bi,.975),**block_ci(m,key,2000)))
    z.to_csv(OUT/f'cross_{des}.csv',index=False)
pd.DataFrame(records).to_csv(OUT/'rematch.csv',index=False)


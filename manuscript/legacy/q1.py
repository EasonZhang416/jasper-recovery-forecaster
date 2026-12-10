# Legacy analysis script q1.py from 8 Dec 2026 (manuscript figures), copied unchanged except for the data path.
# Run: JASPER_LEGACY_DATA=<package>/data python -I manuscript/legacy/q1.py  (see manuscript/README.md)
import pandas as pd, numpy as np
import os; D=os.environ['JASPER_LEGACY_DATA'].rstrip('/')+'/'  # round 3: was the fixed path '/mnt/project-files/jasper-data/'
d=pd.read_csv(D+'jasper_100m_forest_cells_analysis.csv'); c=pd.read_csv(D+'jasper_100m_control_cells.csv')
print(d.severity_class_cfs.value_counts(), d.severity_class_cfs.value_counts(normalize=True).round(3))
print('blocks',d.block_2km.nunique(), d.block_2km_merged.nunique())
yrs=range(2019,2027)
order=['Unburned or unchanged','Low','Moderate','High','Extreme']
g=d.groupby('severity_class_cfs')
for v in ['ndvi','nbr']:
    t=g[[f'{v}_{y}' for y in yrs]].median().reindex(order).round(3); t.loc['All burned']=d[[f'{v}_{y}' for y in yrs]].median().round(3); t.loc['Control']=c[[f'{v}_{y}' for y in yrs]].median().round(3); print(t.to_string())
cols=['dnbr_x1000','deficit_2026','deficit_2026_adj','rebound_2026','rebound_2026_adj','nbr_recovery_ratio_2026','seed_source_dist_m','scanfi2020_pine_share','heat_load_index','elevation_m','topographic_wetness_index']
print(g[cols].median().reindex(order).round(3).T.to_string())
print(d[cols].describe().round(3).T.to_string())
# share of NDVI vs NBR regained
for v in ['ndvi','nbr']:
    r=(d[f'{v}_2026']-d[f'{v}_2024'])/(d[f'{v}_2023']-d[f'{v}_2024'])
    print(v,'regained median by class'); print(r.groupby(d.severity_class_cfs).median().reindex(order).round(3), r.median())
print('prefire declining',d.prefire_declining.sum(), d.prefire_declining.mean())
print('control median elev',c.elevation_m.median(), d.elevation_m.median())
print(c[[f'ctrl_ndvi_{y}' for y in [2023,2024,2025,2026]]].median() if 'ctrl_ndvi_2023' in c else '')
print(d[['ctrl_ndvi_2023','ctrl_ndvi_2026','ctrl_change_2023_2026']].median())
print('rr nan',d.nbr_recovery_ratio_2026.isna().sum(), 'rr quantiles', d.nbr_recovery_ratio_2026.quantile([.01,.25,.5,.75,.99]).round(3).tolist())
print(d.lagging_q25.value_counts(dropna=False))

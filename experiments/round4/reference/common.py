"""Research-only data adapters. Set JASPER_REPO and JASPER_PACKAGE."""
from pathlib import Path
import os
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'results'
OUT.mkdir(exist_ok=True)
REPO = Path(os.environ['JASPER_REPO'])
PACKAGE = Path(os.environ['JASPER_PACKAGE'])
GROUP = 'block_2km_merged'
COMMON = ['pre','post','nbrpre','nbrpost','burn','heat','seed','elevation_m','slope_deg','topographic_wetness_index']
def data(fire):
    if fire == 'jasper':
        d=pd.read_csv(PACKAGE/'data/jasper_100m_forest_cells_analysis.csv').dropna(subset=['lagging_q25']).copy()
        cols=['ndvi_2023','ndvi_2024','nbr_2023','nbr_2024','dnbr_x1000','seed_source_dist_m','ndvi_2025','ndvi_2026','nbr_2026','deficit_2026_adj']
    elif fire == 'chetamon':
        d=pd.read_csv(REPO/'data/derived/v2/chetamon_100m_cells_v2.csv').query('eligible_at_issue').copy()
        cols=['ndvi_pre2022','ndvi_post2022ia','nbr_pre2022','nbr_post2022ia','dnbr_initial_x1000','seed_source_dist_initial_m','ndvi_2023','ndvi_2024','nbr_2024','deficit_2024_adj']
    else: raise ValueError('Only the two development fires are supported')
    for key,col in zip(['pre','post','nbrpre','nbrpost','burn','seed','year1','year2','future_nbr','deficit'],cols):d[key]=d[col]
    h=pd.read_csv(REPO/'data/derived/v2'/f'{fire}_heat_load_cells.csv').set_index('cell_id')
    d['heat']=d.cell_id.map(h.heat_load_index)
    d['sev']=pd.cut(d.burn,[100,270,440,660,np.inf],labels=False)
    d['ratio']=(d.future_nbr-d.nbrpost)/(d.nbrpre-d.nbrpost)
    d['absolute']=-d.future_nbr
    d['slow_ratio']=-d.ratio
    return d.reset_index(drop=True)
def cuts(a,key):
    return a.groupby('sev')[key].quantile(.75)
def label(a,key,thresholds):
    return (a[key]>=a.sev.map(thresholds)).astype(int).to_numpy()


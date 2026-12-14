"""Sensitivity to image dates in two archived Sentinel-2 pixel windows only."""
import json,sys,numpy as np
from common import REPO
sys.path.insert(0,str(REPO))
from upstream.source_sample import composite
for p in sorted((REPO/'tests/fixtures/source_sample').glob('*.npz')):
    if p.name.startswith('terrain'):continue
    with np.load(p) as z:
        rows=json.loads(str(z['meta']))['items'];dates=np.array([i['id'].split('_')[2][:8] for i in rows])
        for name,idx in [('all',np.ones(len(rows),bool)),('aug_only',np.array([d[4:6]=='08' for d in dates])),('sep_only',np.array([d[4:6]=='09' for d in dates]))]:
            if not idx.any():continue
            nd,nb,n=composite(z['values'][idx],[row for row,keep in zip(rows,idx) if keep])
            print(p.stem,name,len(set(dates[idx])),round(float(np.nanmean(nd)),4),round(float(np.nanmean(nb)),4),round(float(np.mean(n)),2))

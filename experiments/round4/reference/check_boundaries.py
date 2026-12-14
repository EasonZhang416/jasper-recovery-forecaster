"""Independent downstream/weather and upstream integrity checks. Supply optional audit paths as arguments."""
import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.model_selection import GroupKFold
from common import REPO,PACKAGE
from replay_integrity import canonical_geometry
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser()
    for key in ['native','replay','inventory']:p.add_argument('--'+key,type=Path)
    args=p.parse_args()
    if args.native:
        base=REPO/'data/derived/v3'
        for f in sorted(base.iterdir()):
            print('native byte match',f.name,digest(f)==digest(args.native/'data/derived/v3'/f.name))
    if args.inventory:
        rows=list(csv.DictReader(args.inventory.open()))
        changes=[r['relative_package_path'] for r in rows if digest(PACKAGE/r['relative_package_path'])!=r['sha256']]
        print('original inventory',len(rows),'changed',changes);assert not changes
    if args.replay:
        release=REPO/'experiments/results/eight_visits'
        for f in ['patches.csv','issue_cells.csv','patch_outcomes.csv','patches.geojson']:
            print('sealed replay byte match',f,digest(release/f)==digest(args.replay/f))
        docs=[json.loads((r/'patches.geojson').read_text()) for r in [release,args.replay]]
        assert canonical_geometry(docs[0])==canonical_geometry(docs[1]);print('canonical geometry identical')
        print('polygons with holes',sum(len(f['geometry']['coordinates'])>1 for f in docs[0]['features'] if f['geometry']['type']=='Polygon'))
    d=pd.read_csv(PACKAGE/'data/jasper_100m_forest_cells_analysis.csv').dropna(subset=['lagging_q25']).reset_index(drop=True)
    a=d.gs_cmi_anom_2025_mm; bands=d.elevation_m//200
    def supported(train,test,asked):
        stats=a.iloc[train].groupby(bands.iloc[train]).agg(['min','max'])
        return ((asked>=bands.iloc[test].map(stats['min']))&(asked<=bands.iloc[test].map(stats['max']))).to_numpy()
    issued=json.loads((REPO/'site/data/report.json').read_text())['scenarios']['checks']
    for sign,name in [(-1,'drier'),(1,'wetter')]:
        req=a+sign*round(a.std(ddof=0),1);oldv=req.clip(a.min(),a.max());ix=np.arange(len(a))
        old=supported(ix,ix,oldv);same=old.copy();updated=old.copy()
        for train,test in GroupKFold(10).split(d,groups=d.block_2km_merged):
            same[test]=supported(train,test,oldv.iloc[test])
            updated[test]=supported(train,test,req.iloc[test].clip(np.minimum(a.iloc[test],a.iloc[train].min()),np.maximum(a.iloc[test],a.iloc[train].max())))
        for suffix,mask in [('fold_bands_same_values',same),('new_flags',updated)]:
            delta=int((mask!=old).sum());print(name,suffix,delta);assert issued[f'{name}_old_flags_vs_{suffix}']==delta
if __name__=='__main__':main()

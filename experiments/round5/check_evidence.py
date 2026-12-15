"""Regression checks for the delivered frozen development results. No external service."""
from pathlib import Path
import pandas as pd,numpy as np,json,hashlib
from scipy.spatial.distance import pdist
R=Path(__file__).resolve().parent/'results'
csv=lambda n:pd.read_csv(R/(n+'.csv'))
def test_calibration():
    w=csv('transfer').query('severity==-1').set_index('method')
    assert np.allclose(w.brier,w.constant+w.miscalibration-w.discrimination,atol=1e-10)
    assert abs(w.at['issue_z','brier']-.18077)<.0001
    assert abs(w.at['raw','auc']-w.at['raw_prior25','auc'])<1e-10
    c=json.loads((R/'corrected_std.json').read_text())
    assert c['cells']['target_reference']==3922
    assert abs(c['rows'][-1]['brier']-w.at['issue_z','brier'])<.00001
    assert w.at['raw','n']==3917 and w.at['raw','flagged']*3917>2550
def test_pairs():
    for design in csv('rematch').design.unique():
        t=csv('cross_'+design)
        assert t.block.notna().all()
        assert len(set(t.north_id)|set(t.south_id))==2*len(t)
        assert np.allclose(t.ratio-t.LR,t.E)
    h=csv('cross_S2')
    assert len(h)==542 and abs(h.LR.mean()-.05622)<1e-4
    assert abs(csv('cross_balanced').plac).max()<=.0100001
    assert len(csv('scenes'))==30
    assert len(csv('influence'))==36
def test_seed():
    w=csv('seed_identity').pivot(index='spec',columns='y',values='beta')
    assert np.allclose(w.gain,w.future_nbr+w.negative_post)
    assert np.allclose(w.ratio,w.remainder+w.gain_over_fixed)
    assert not any(x in (R/'seed_distance.json').read_text() for x in ['NaN','Infinity'])
def test_cost():
    w=csv('survey');assert (w['count']==w.k).all()
    assert (w.mean_cost<=w.cap+1e-4).all()
    assert list(w.query('k==8 and method=="severity"').hits)==[1,2,2]
    assert csv('monitor_zero').query('method=="coverage"').hi.min()>0
    import os
    p=Path(os.environ['JASPER_REPO'])/'experiments/results/eight_visits/patches.csv'
    d=pd.read_csv(p).set_index('patch_id')
    w=pd.read_csv(R/'survey_draws.csv.gz')
    for r in w.drop_duplicates('ids').itertuples():
        a=d.loc[r.ids.split()]
        assert len(a)==r.k and pdist(a[['visit_x','visit_y']]).min()>=500
        assert a.road_m.mean()<=r.cap+1e-5
def test_time():
    a=csv('forecast');assert len(a)==64
    assert a.query('method=="hist"').covered.count()==3
    assert csv('catalog').year.max()==2022
    assert json.loads((R/'design.draft.json').read_text())['student_approval'] is None
    for r in csv('exclusion').itertuples():
        assert hashlib.sha256((R/f'train_allowed_{r.buffer_m}m.tif').read_bytes()).hexdigest()==r.sha256
def test_identity():
    a=csv('inventory');assert len(a)==302 and (a.current==a.sha256).all()
    d=json.loads((R/'versions.json').read_text())
    assert all(x[-1] is True for x in d['live']) and len(d['live'])==29
    assert d['repo']['claims']==24
    assert json.loads((R/'historical.json').read_text())['matches']==83


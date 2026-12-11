"""Independent refit of released shared-feature transfer, fixed label sensitivity, and held-out decision IDs."""
import hashlib,json
import numpy as np,pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score,brier_score_loss
from common import REPO,PACKAGE
def model():
    return HistGradientBoostingClassifier(learning_rate=.04,max_leaf_nodes=31,min_samples_leaf=40,l2_regularization=1,early_stopping=False,random_state=42,max_iter=500)
def main():
    j=pd.read_csv(PACKAGE/'data/jasper_100m_forest_cells_analysis.csv').dropna(subset=['lagging_q25']).copy()
    c=pd.read_csv(REPO/'data/derived/v2/chetamon_100m_cells_v2.csv').query('eligible_at_issue').copy()
    v3=pd.read_csv(REPO/'data/derived/v3/chetamon_outcome_support.csv')
    print('eligible',len(c),'v3 schema',list(v3.columns))
    for fire,d,pre,post in [('jasper',j,'2023','2024'),('chetamon',c,'pre2022','post2022ia')]:
        h=pd.read_csv(REPO/f'data/derived/v2/{fire}_heat_load_cells.csv').set_index('cell_id')
        d['heat_load_index']=d.cell_id.map(h.heat_load_index)
        d['ndvi_pre']=d['ndvi_'+pre];d['ndvi_post']=d['ndvi_'+post]
    k=c[c.outcome_available_2024].copy()
    k['dnbr_x1000']=k.dnbr_initial_x1000;k['seed_source_dist_m']=k.seed_source_dist_initial_m
    features=['dnbr_x1000','ndvi_pre','ndvi_post','heat_load_index','topographic_wetness_index','slope_deg','elevation_m','seed_source_dist_m','scanfi2020_pine_share','scanfi2020_age_years']
    yj=j.lagging_q25.to_numpy(int);oof=np.zeros(len(j))
    for tr,te in GroupKFold(10).split(j,groups=j.block_2km_merged):
        oof[te]=model().fit(j.iloc[tr][features],yj[tr]).predict_proba(j.iloc[te][features])[:,1]
    threshold=np.quantile(oof,.75);p=model().fit(j[features],yj).predict_proba(k[features])[:,1]
    ratio=(k.nbr_2024-k.nbr_post2022ia)/(k.nbr_pre2022-k.nbr_post2022ia);sev=pd.cut(k.dnbr_x1000,[100,270,440,660,np.inf],labels=False)
    y=ratio<=ratio.groupby(sev).transform('quantile',q=.25);qa=(k.valid_px_nbr_post2022ia>=20)&(k.valid_px_ndvi_post2022ia>=20)
    q_y=ratio[qa]<=ratio[qa].groupby(sev[qa]).transform('quantile',q=.25)
    ids=sorted(k.cell_id[p>=threshold].astype(int));digest=hashlib.sha256(','.join(map(str,ids)).encode()).hexdigest()
    expected=json.loads((REPO/'site/data/report.json').read_text())['transfer']['chetamon_flagged_ids_sha256']
    print(dict(n=len(k),cutoff=threshold,flagged=len(ids),sha=digest,expected=expected,auc=roc_auc_score(y,p),brier=brier_score_loss(y,p),qa_excluded=sum(~qa),switched=sum(q_y!=y[qa]),fixed_qa_auc=roc_auc_score(y[qa],p[qa]),local_qa_auc=roc_auc_score(q_y,p[qa])))
    assert digest==expected
if __name__=='__main__':main()

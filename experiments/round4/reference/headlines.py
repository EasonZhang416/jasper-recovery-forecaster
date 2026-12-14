"""Independent label definitions, fit loop, AUC and stricter proxy ablation using release features."""
import sys
import numpy as np,pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score,brier_score_loss
from common import *
sys.path.insert(0,str(REPO))
from pipeline import config as C,load
def main():
    m=load.load_jasper().dropna(subset=['lagging_q25']).reset_index(drop=True)
    groups=m[GROUP].to_numpy();sev=m.severity_class_cfs
    ratio=(m.nbr_2026-m.nbr_2024)/(m.nbr_2023-m.nbr_2024)
    targets={'ratio':ratio<=ratio.groupby(sev).transform('quantile',q=.25),'absolute':m.nbr_2026<=m.nbr_2026.groupby(sev).transform('quantile',q=.25),'deficit':m.deficit_2026_adj>=m.deficit_2026_adj.groupby(sev).transform('quantile',q=.75)}
    print('table labels vs recomputed',int((targets['ratio']!=m.lagging_q25.astype(bool)).sum()),flush=True)
    # Use released label for comparability if CSV rounding changes a boundary.
    targets['ratio']=m.lagging_q25.astype(bool)
    omit=set(C.RATIO_TERM_FEATURES)|{'ndvi_post','nb300_ndvi_post','nb600_ndvi_post','nb300_hi','nb600_hi'}
    F=C.FEATURES_JASPER; rows=[]
    for key,cols in [('ratio',F),('absolute',F),('deficit',F),('partial_ablation',[f for f in F if f not in omit]),('also_drop_seed',[f for f in F if f not in omit and 'seed' not in f])]:
        y=targets.get(key,targets['ratio']).to_numpy();x=m[cols].to_numpy();p=np.zeros(len(y))
        for a,b in GroupKFold(10).split(x,groups=groups):
            mod=HistGradientBoostingClassifier(max_iter=500,max_leaf_nodes=31,min_samples_leaf=40,learning_rate=.04,l2_regularization=1,early_stopping=False,random_state=42)
            p[b]=mod.fit(x[a],y[a]).predict_proba(x[b])[:,1]
        rows.append(dict(endpoint=key,features=len(cols),auc=roc_auc_score(y,p),brier=brier_score_loss(y,p)))
        pd.DataFrame(rows).to_csv(OUT/'headline_refits.csv',index=False)
if __name__=='__main__':main()


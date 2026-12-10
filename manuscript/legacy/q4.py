# Legacy analysis script q4.py from 8 Dec 2026 (manuscript figures), copied unchanged except for the data path.
# Run: JASPER_LEGACY_DATA=<package>/data python -I manuscript/legacy/q4.py  (see manuscript/README.md)
import pandas as pd, numpy as np, shap, json
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, recall_score, f1_score, precision_score, r2_score, mean_absolute_error
import os; D=os.environ['JASPER_LEGACY_DATA'].rstrip('/')+'/'  # round 3: was the fixed path '/mnt/project-files/jasper-data/'
d=pd.read_csv(D+'jasper_100m_forest_cells_analysis.csv')
d=d[d.lagging_q25.notna()].copy()
d['ndvi_pre']=d.ndvi_2023; d['nbr_pre']=d.nbr_2023; d['ndvi_post']=d.ndvi_2024; d['nbr_post']=d.nbr_2024
F=['dnbr_x1000','ndvi_pre','nbr_pre','ndvi_post','nbr_post','heat_load_index','topographic_wetness_index','slope_deg','elevation_m','seed_source_dist_m','scanfi2020_pine_share','scanfi2020_age_years','scanfi2020_biomass_t_ha','scanfi2020_height_m','prefire_ndvi_trend_per_yr']
d=d.dropna(subset=F)
X=d[F].values; y=d.lagging_q25.astype(bool).astype(int).values; g=d.block_2km_merged.values
print('n',len(d),'pos rate',y.mean())
gkf=GroupKFold(n_splits=10)
P={'rf':np.zeros(len(y)),'lr':np.zeros(len(y))}
for tr,te in gkf.split(X,y,g):
    rf=RandomForestClassifier(n_estimators=400,min_samples_leaf=5,max_features='sqrt',class_weight='balanced',n_jobs=-1,random_state=0).fit(X[tr],y[tr])
    P['rf'][te]=rf.predict_proba(X[te])[:,1]
    lr=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=2000)).fit(X[tr],y[tr])
    P['lr'][te]=lr.predict_proba(X[te])[:,1]
res={}
for k,p in P.items():
    pr=(p>=0.5).astype(int)
    # also top-25% flag
    t=(p>=np.quantile(p,0.75)).astype(int)
    res[k]=dict(auc=roc_auc_score(y,p),recall=recall_score(y,pr),precision=precision_score(y,pr),f1=f1_score(y,pr),flagged=pr.mean(),recall_top25=recall_score(y,t),prec_top25=precision_score(y,t))
    # per-fold auc spread
    fa=[roc_auc_score(y[te],p[te]) for tr,te in gkf.split(X,y,g) if len(set(y[te]))>1]
    res[k]['fold_auc_min']=min(fa); res[k]['fold_auc_max']=max(fa)
print(pd.DataFrame(res).round(3).to_string())
# random split comparison for leakage illustration
from sklearn.model_selection import KFold
pr=np.zeros(len(y))
for tr,te in KFold(10,shuffle=True,random_state=0).split(X):
    pr[te]=RandomForestClassifier(n_estimators=200,min_samples_leaf=5,class_weight='balanced',n_jobs=-1,random_state=0).fit(X[tr],y[tr]).predict_proba(X[te])[:,1]
print('RF random-split AUC',round(roc_auc_score(y,pr),3))
# SHAP on full-fit RF
rf=RandomForestClassifier(n_estimators=300,min_samples_leaf=5,class_weight='balanced',n_jobs=-1,random_state=0).fit(X,y)
rng=np.random.default_rng(1); s=rng.choice(len(y),2000,replace=False)
sv=shap.TreeExplainer(rf).shap_values(X[s])
sv=sv[1] if isinstance(sv,list) else (sv[:,:,1] if sv.ndim==3 else sv)
imp=pd.Series(np.abs(sv).mean(0),index=F).sort_values(ascending=False)
print('SHAP mean|.|'); print(imp.round(4).to_string())
# direction: corr of feature value with shap
dirn={f:np.corrcoef(X[s][:,i],sv[:,i])[0,1] for i,f in enumerate(F)}
print(pd.Series(dirn).round(2).to_string())
imp.to_csv('shap_imp.csv')
# regression benchmark: deficit_2026_adj and RR
for yn in ['deficit_2026_adj','nbr_recovery_ratio_2026']:
    yy=d[yn].values; pr=np.zeros(len(yy)); pl=np.zeros(len(yy))
    for tr,te in gkf.split(X,yy,g):
        pr[te]=RandomForestRegressor(n_estimators=300,min_samples_leaf=5,max_features=0.5,n_jobs=-1,random_state=0).fit(X[tr],yy[tr]).predict(X[te])
        pl[te]=LinearRegression().fit(X[tr],yy[tr]).predict(X[te])
    print(yn,'RF R2',round(r2_score(yy,pr),3),'MAE',round(mean_absolute_error(yy,pr),4),'| linear R2',round(r2_score(yy,pl),3),'MAE',round(mean_absolute_error(yy,pl),4))
# sensitivity q20 q33
for q in ['lagging_q20','lagging_q33']:
    yq=d[q].astype(bool).astype(int).values; p1=np.zeros(len(yq)); p2=np.zeros(len(yq))
    for tr,te in gkf.split(X,yq,g):
        p1[te]=RandomForestClassifier(n_estimators=200,min_samples_leaf=5,class_weight='balanced',n_jobs=-1,random_state=0).fit(X[tr],yq[tr]).predict_proba(X[te])[:,1]
        p2[te]=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=2000)).fit(X[tr],yq[tr]).predict_proba(X[te])[:,1]
    print(q,'RF AUC',round(roc_auc_score(yq,p1),3),'LR AUC',round(roc_auc_score(yq,p2),3))
d.assign(p_rf=P['rf'],p_lr=P['lr'])[['cell_id','lon','lat','severity_class_cfs','lagging_q25','p_rf','p_lr']].to_csv('q4_preds.csv',index=False)

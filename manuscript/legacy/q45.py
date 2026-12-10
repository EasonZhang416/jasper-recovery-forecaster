# Legacy analysis script q45.py from 8 Dec 2026 (manuscript figures), copied unchanged except for the data path.
# Run: JASPER_LEGACY_DATA=<package>/data python -I manuscript/legacy/q45.py  (see manuscript/README.md)
import pandas as pd, numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, recall_score, f1_score, precision_score, r2_score
from scipy import stats
import os; D=os.environ['JASPER_LEGACY_DATA'].rstrip('/')+'/'  # round 3: was the fixed path '/mnt/project-files/jasper-data/'
d=pd.read_csv(D+'jasper_100m_forest_cells_analysis.csv'); d=d[d.lagging_q25.notna()].copy()
d['ndvi_pre']=d.ndvi_2023; d['nbr_pre']=d.nbr_2023; d['ndvi_post']=d.ndvi_2024; d['nbr_post']=d.nbr_2024
F=['dnbr_x1000','ndvi_pre','ndvi_post','heat_load_index','topographic_wetness_index','slope_deg','elevation_m','seed_source_dist_m','scanfi2020_pine_share','scanfi2020_age_years','scanfi2020_biomass_t_ha','scanfi2020_height_m','prefire_ndvi_trend_per_yr']
dd=d.dropna(subset=F); X=dd[F].values; y=dd.lagging_q25.astype(bool).astype(int).values; g=dd.block_2km_merged.values
p=np.zeros(len(y)); pl=np.zeros(len(y))
for tr,te in GroupKFold(10).split(X,y,g):
    p[te]=RandomForestClassifier(n_estimators=200,min_samples_leaf=5,class_weight='balanced',n_jobs=-1,random_state=0).fit(X[tr],y[tr]).predict_proba(X[te])[:,1]
    pl[te]=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=2000)).fit(X[tr],y[tr]).predict_proba(X[te])[:,1]
print('no NBR pre/post: RF AUC',round(roc_auc_score(y,p),3),'LR',round(roc_auc_score(y,pl),3))
# Transfer
t=pd.read_csv(D+'transfer_test/transfer_test_cells_jasper2024_chetamon2022.csv')
T=['dnbr_x1000','ndvi_pre','ndvi_post','heat_load_index','topographic_wetness_index','slope_deg','elevation_m','seed_source_dist_m','scanfi2020_pine_share','scanfi2020_age_years']
t=t.dropna(subset=T+['lagging_q25'])
J=t[t.fire=='jasper_2024']; C=t[t.fire=='chetamon_2022']
print('J',len(J),'C',len(C), 'C pos',C.lagging_q25.astype(bool).mean())
yj=J.lagging_q25.astype(bool).astype(int).values; yc=C.lagging_q25.astype(bool).astype(int).values
# Jasper block CV with these features
pj=np.zeros(len(yj)); pjl=np.zeros(len(yj))
for tr,te in GroupKFold(10).split(J[T],yj,J.block_2km_merged):
    pj[te]=RandomForestClassifier(n_estimators=200,min_samples_leaf=5,class_weight='balanced',n_jobs=-1,random_state=0).fit(J[T].values[tr],yj[tr]).predict_proba(J[T].values[te])[:,1]
    pjl[te]=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=2000)).fit(J[T].values[tr],yj[tr]).predict_proba(J[T].values[te])[:,1]
rf=RandomForestClassifier(n_estimators=400,min_samples_leaf=5,class_weight='balanced',n_jobs=-1,random_state=0).fit(J[T].values,yj)
lr=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=2000)).fit(J[T].values,yj)
pc=rf.predict_proba(C[T].values)[:,1]; pcl=lr.predict_proba(C[T].values)[:,1]
def m(yv,pv): pr=pv>=0.5; return dict(auc=round(roc_auc_score(yv,pv),3),recall=round(recall_score(yv,pr),3),precision=round(precision_score(yv,pr),3),f1=round(f1_score(yv,pr),3),flagged=round(pr.mean(),3))
print('Jasper CV RF',m(yj,pj)); print('Jasper CV LR',m(yj,pjl)); print('Chetamon RF',m(yc,pc)); print('Chetamon LR',m(yc,pcl))
# regression transfer deficit_y2_adj
r=RandomForestRegressor(n_estimators=300,min_samples_leaf=5,max_features=0.5,n_jobs=-1,random_state=0).fit(J[T].values,J.deficit_y2_adj.values)
pr=r.predict(C[T].values); print('deficit_y2_adj transfer R2',round(r2_score(C.deficit_y2_adj,pr),3),'r',round(np.corrcoef(C.deficit_y2_adj,pr)[0,1],3),'mean bias',round((pr-C.deficit_y2_adj).mean(),4))
print(C[['dnbr_x1000','ndvi_pre','ndvi_post','ndvi_y2','deficit_y2_adj','nbr_recovery_ratio_y2','seed_source_dist_m','scanfi2020_pine_share']].median().round(3))
# Q5
print('\nQ5')
s=d[d.inat_records_postfire>0]
print('cells with records',len(s),'records',int(d.inat_records_postfire.sum()))
for k,gr in s.groupby('lagging_q25'):
    print(k,len(gr),'records',int(gr.inat_records_postfire.sum()),'tree share',round(gr.inat_tree_records_postfire.sum()/gr.inat_records_postfire.sum(),3),'introduced share',round(gr.inat_introduced_records_postfire.sum()/gr.inat_records_postfire.sum(),3),'species/cell median',gr.inat_species_postfire.median())
a=s.groupby('lagging_q25')[['inat_tree_records_postfire','inat_introduced_records_postfire','inat_records_postfire']].sum()
for col in ['inat_tree_records_postfire','inat_introduced_records_postfire']:
    tab=np.c_[a[col].values,(a.inat_records_postfire-a[col]).values]; print(col,tab.tolist(),'chi2 p',round(stats.chi2_contingency(tab)[1],3))

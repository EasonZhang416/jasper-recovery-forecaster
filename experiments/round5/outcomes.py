from transfer import *
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error
j,c=data('jasper'),data('chetamon')
for d in [j,c]:
    d['loss']=d.pre-d.year2
    d['control']=d.deficit-d.loss
    d['low_ndvi']=-d.year2
    d['low_gain']=d.post-d.year2
c=c[c.outcome_available_2024].copy()
rows=[]; shifts=[]
for name in ['slow_ratio','absolute','loss','deficit','low_ndvi','low_gain','control']:
    a=j.dropna(subset=[name]);b=c.dropna(subset=[name])
    for f,d in [('J',a),('C',b)]:
        for s,g in d.groupby('sev'):
            shifts.append([name,f,s,len(g),g[name].mean(),g[name].std(),g[name].quantile(.75),g[name].corr(g.pre),g[name].corr(g.burn),g[name].corr(g.control)])
    # continuous scores, regroup using training-only thresholds inside each Jasper fold
    for flag,features in [('full',FEATURES),('no_spectral',FEATURES[3:])]:
        def predict(train,test):
            return HistGradientBoostingRegressor(max_iter=140,max_leaf_nodes=15,min_samples_leaf=40,learning_rate=.05,l2_regularization=1,early_stopping=False,random_state=42).fit(train[features],train[name]).predict(test[features])
        def record(d,p,T,test):
            t=np.asarray(T);y=(d[name].values>=t).astype(int);z=p-t
            rows.append(dict(target=name,model=flag,test=test,n=len(y),mae=mean_absolute_error(d[name],p),pred_minus_obs=(p-d[name]).mean(),rate=y.mean(),flag=(z>=0).mean(),auc=roc_auc_score(y,z),ap=average_precision_score(y,z),within_sev_auc=np.mean([roc_auc_score(y[d.sev==s],p[d.sev==s]) for s in range(4) if len(set(y[d.sev==s]))==2])))
        p=np.zeros(len(a));t=p.copy()
        for tr,te in GroupKFold(5).split(a,groups=a[GROUP]):
            p[te]=predict(a.iloc[tr],a.iloc[te]);t[te]=a.sev.iloc[te].map(cuts(a.iloc[tr],name))
        record(a,p,t,'J_block')
        p=predict(a,b)
        for source,d in [('J',a),('C',b)]:record(b,p,b.sev.map(cuts(d,name)),'C_'+source+'cut')
pd.DataFrame(rows).to_csv(OUT/'outcomes.csv',index=False)
pd.DataFrame(shifts,columns='target fire sev n mean sd p75 r_pre r_burn r_control'.split()).to_csv(OUT/'outcome_shift.csv',index=False)


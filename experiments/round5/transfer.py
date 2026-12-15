"""Independent shared-feature experiment. Fixed outcomes and grouped paired contrasts."""
from common import data, label, cuts, OUT, GROUP
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from scipy.optimize import brentq, minimize
from scipy.stats import wasserstein_distance
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score,average_precision_score
from sklearn.isotonic import IsotonicRegression

FEATURES=['burn','pre','post','heat','topographic_wetness_index','slope_deg','elevation_m','seed','scanfi2020_pine_share','scanfi2020_age_years']
def model():
    return HistGradientBoostingClassifier(max_iter=500,learning_rate=.04,max_leaf_nodes=31,min_samples_leaf=40,l2_regularization=1,early_stopping=False,random_state=42)
def standard(x,ref):
    return (x-ref.mean())/ref.std().replace(0,1)
def shift_prior(score,prior=.25):
    z=logit(np.clip(score,1e-7,1-1e-7))
    offset=brentq(lambda c: expit(z+c).mean()-prior,-40,40)
    return expit(z+offset)
def diagnostics(y,p,cut):
    y=np.asarray(y);p=np.asarray(p);z=logit(np.clip(p,1e-7,1-1e-7))
    a,b=minimize(lambda c:np.logaddexp(0,c[0]+c[1]*z).sum()-y@(c[0]+c[1]*z),[0.,1.]).x
    iso=IsotonicRegression().fit_transform(p,y)
    # Exact CORP decomposition. Isotonic values describe the sample, never used to predict.
    bs=np.mean((p-y)**2); calibrated=np.mean((iso-y)**2);unc=np.var(y)
    return dict(n=len(p),prevalence=y.mean(),pred_mean=p.mean(),auc=roc_auc_score(y,p),ap=average_precision_score(y,p),brier=bs,constant=unc,miscalibration=bs-calibrated,discrimination=unc-calibrated,intercept=a,slope=b,flagged=np.mean(p>=cut),precision25=y[np.argsort(-p,kind='stable')[:round(len(y)*.25)]].mean())
def main():
    j=data('jasper');allc=data('chetamon'); c=allc[allc.outcome_available_2024].reset_index(drop=True)
    x=j[FEATURES];v=c[FEATURES];u=allc[FEATURES]
    yj=j.lagging_q25.astype(int).values; y=label(c,'slow_ratio',cuts(c,'slow_ratio'))
    drift=[]
    for col in FEATURES:
        drift.append(dict(feature=col,jasper_mean=x[col].mean(),chetamon_mean=u[col].mean(),standardized_shift=(u[col].mean()-x[col].mean())/x[col].std(),wasserstein_sd=wasserstein_distance(x[col].dropna(),u[col].dropna())/x[col].std()))
    pd.DataFrame(drift).to_csv(OUT/'feature_shift.csv',index=False)
    oof=np.zeros(len(j))
    for tr,te in GroupKFold(10).split(x,groups=j[GROUP]):
        oof[te]=model().fit(x.iloc[tr],yj[tr]).predict_proba(x.iloc[te])[:,1]
    cut=np.quantile(oof,.75);print('OOF threshold',cut,flush=True)
    raw=model().fit(x,yj);zfit=model().fit(standard(x,x),yj)
    scores={'raw':raw.predict_proba(v)[:,1], 'pr4_scored_z':zfit.predict_proba(standard(v,v))[:,1], 'issue_z':zfit.predict_proba(standard(v,u))[:,1]}
    for n in [1,2,3]:
        w=v.copy();w.iloc[:,:n]=standard(v,u).iloc[:,:n]*x.std().iloc[:n]+x.mean().iloc[:n]
        scores['spectral_'+str(n)]=raw.predict_proba(w)[:,1]
    def robust(a):return (a-a.median())/(a.quantile(.75)-a.quantile(.25)).replace(0,1)
    scores['robust']=model().fit(robust(x),yj).predict_proba(robust(u).loc[allc.outcome_available_2024])[:,1]
    scores['rank']=model().fit(x.rank(pct=True),yj).predict_proba(u.rank(pct=True).loc[allc.outcome_available_2024])[:,1]
    for key in ['raw','issue_z']:scores[key+'_prior25']=shift_prior(scores[key])
    # Secondary benchmark uses no fitted Chetamon parameters, only a known prevalence and score ranks.
    scores['rank_transport']=np.quantile(oof,pd.Series(scores['raw']).rank(pct=True))
    for mode in ['leave_block_out','one_block_reference']:
        p=np.zeros(len(c))
        for block in c[GROUP].unique():
            te=c[GROUP]==block
            ref=u.loc[(allc[GROUP]!=block) if mode=='leave_block_out' else (allc[GROUP]==block)]
            p[te]=zfit.predict_proba(standard(v.loc[te],ref))[:,1]
        scores[mode]=p
    records=[];intervals=[]
    for name,p in scores.items():
        for sev in [-1,0,1,2,3]:
            mask=np.ones(len(c),bool) if sev==-1 else c.sev.values==sev
            if len(np.unique(y[mask]))==2:records.append(dict(method=name,severity=sev,**diagnostics(y[mask],p[mask],cut)))
    pd.DataFrame(records).to_csv(OUT/'transfer.csv',index=False)
    pd.DataFrame(dict(cell_id=c.cell_id,block=c[GROUP],label=y,**scores)).to_csv(OUT/'transfer_scores.csv',index=False)
    groups=pd.factorize(c[GROUP])[0];m=groups.max()+1
    rng=np.random.default_rng(20261214); draws=rng.multinomial(m,[1/m]*m,2000)
    for a,b in [('issue_z','raw'),('issue_z','constant'),('issue_z','raw_prior25'),('pr4_scored_z','issue_z'),('rank','raw'),('rank_transport','raw')]:
        q=scores[b] if b!='constant' else .25
        delta=(scores[a]-y)**2-(q-y)**2
        bs=draws@np.bincount(groups,weights=delta)/(draws@np.bincount(groups))
        intervals.append(dict(method=a,reference=b,delta=delta.mean(),lo=np.quantile(bs,.025),hi=np.quantile(bs,.975)))
    pd.DataFrame(intervals).to_csv(OUT/'paired_brier.csv',index=False)
if __name__=='__main__':main()

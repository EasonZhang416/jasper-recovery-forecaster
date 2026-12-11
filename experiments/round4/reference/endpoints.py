"""Buffered outer northing bands, grouped inner selection, transfer and measurement stress."""
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.ensemble import HistGradientBoostingClassifier as HGB
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss
from common import *
KEYS=['slow_ratio','absolute','deficit']
def clean(f):
    d=data(f)
    if f=='chetamon':d=d[d.outcome_available_2024]
    return d.dropna(subset=KEYS+['sev']).reset_index(drop=True)
def tree(leaves):
    return HGB(max_iter=120,learning_rate=.06,max_leaf_nodes=leaves,l2_regularization=5,min_samples_leaf=50,early_stopping=False,random_state=42)
def linear():
    return make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=.2,max_iter=1000))
def metrics(y,p):
    return dict(n=len(y),positive=y.mean(),auc=roc_auc_score(y,p),ap=average_precision_score(y,p),brier=brier_score_loss(y,p),precision25=y[np.argsort(-p,kind='stable')[:round(len(y)*.25)]].mean())
def best(d,key):
    x=d[COMMON]; scores={l:[] for l in [3,15]}
    for a,b in GroupKFold(3).split(d,groups=d[GROUP]):
        thresholds=cuts(d.iloc[a],key);yt=label(d.iloc[a],key,thresholds);yv=label(d.iloc[b],key,thresholds)
        for l in scores:scores[l].append(brier_score_loss(yv,tree(l).fit(x.iloc[a],yt).predict_proba(x.iloc[b])[:,1]))
    return min(scores,key=lambda l:np.mean(scores[l]))
def main():
    j,c=clean('jasper'),clean('chetamon');rng=np.random.default_rng(42); rows=[];sens=[];choices=[]
    bands=np.searchsorted(np.quantile(j.y_utm,[.2,.4,.6,.8]),j.y_utm,side='right');xy=j[['x_utm','y_utm']].values
    dist=cKDTree
    for key in KEYS:
        y=np.zeros(len(j),int);pred={k:np.zeros(len(j)) for k in ['tuned_tree','linear','terrain_only','training_rate']}
        for b in range(5):
            te=np.where(bands==b)[0];tr=np.where(bands!=b)[0];tr=tr[dist(xy[te]).query(xy[tr])[0]>=1200]
            a,z=j.iloc[tr],j.iloc[te];cut=cuts(a,key);train=label(a,key,cut);y[te]=label(z,key,cut);l=best(a,key)
            choices.append(dict(endpoint=key,band=b,leaves=l,train=len(tr),test=len(te)))
            for name,model,cols in [('tuned_tree',tree(l),COMMON),('linear',linear(),COMMON),('terrain_only',tree(3),['heat','elevation_m','slope_deg','topographic_wetness_index'])]:
                pred[name][te]=model.fit(a[cols],train).predict_proba(z[cols])[:,1]
            pred['training_rate'][te]=train.mean()
        for name,p in pred.items():rows.append(dict(split='five_strips_1200m',endpoint=key,model=name,**metrics(y,p)))
        cut=cuts(j,key);yj=label(j,key,cut);l=best(j,key)
        for name,model in [('tuned_tree',tree(l)),('linear',linear())]:
            p=model.fit(j[COMMON],yj).predict_proba(c[COMMON])[:,1]
            for targ,z in [('external_J_cut',cut),('external_local_quartiles',cuts(c,key))]:
                yc=label(c,key,z);rows.append(dict(split=targ,endpoint=key,model=name,**metrics(yc,p)))
                if targ=='external_local_quartiles':
                    # Local adaptation explicitly uses labelled development blocks.
                    lp=np.log(np.clip(p,1e-6,1-1e-6)/np.clip(1-p,1e-6,1))[:,None];q=np.zeros(len(c))
                    for a,b in GroupKFold(3).split(c,groups=c[GROUP]):
                        q[b]=LogisticRegression().fit(lp[a],yc[a]).predict_proba(lp[b])[:,1]
                    rows.append(dict(split='external_local_adapted',endpoint=key,model=name,**metrics(yc,q)))
        # Hypothetical iid band perturbation, not an estimated sensor-noise distribution.
        for sigma in [.005,.02]:
            flips=[]
            for rep in range(30):
                if key=='slow_ratio':
                    pre=j.nbrpre+rng.normal(0,sigma,len(j));post=j.nbrpost+rng.normal(0,sigma,len(j));z=-(j.future_nbr+rng.normal(0,sigma,len(j))-post)/(pre-post)
                elif key=='absolute':z=j.absolute+rng.normal(0,sigma,len(j))
                else:z=j.deficit+rng.normal(0,2*sigma,len(j)) # four independent NDVI terms
                flips.append(((z>=j.sev.map(cut))!=yj).mean())
            sens.append(dict(endpoint=key,sigma=sigma,mean_flip=np.mean(flips),min_flip=min(flips),max_flip=max(flips)))
    pd.DataFrame(rows).to_csv(OUT/'endpoint.csv',index=False);pd.DataFrame(choices).to_csv(OUT/'inner_choices.csv',index=False);pd.DataFrame(sens).to_csv(OUT/'noise.csv',index=False)
if __name__=='__main__':main()


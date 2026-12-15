"""Fixed score, target block uncertainty for discrimination, and zero-visit checks."""
from common import *
from sklearn.metrics import average_precision_score,roc_auc_score
d=pd.read_csv(OUT/'transfer_scores.csv')
g=pd.factorize(d.block)[0];n=g.max()+1
rng=np.random.default_rng(20261214)
names=['raw','issue_z','rank','spectral_3']
# Group tied scores. Recompute both metrics with common cluster multiplicities.
def curves(weights):
    out=[]
    for key in names:
        order=np.argsort(-d[key].values)
        end=np.r_[np.flatnonzero(np.diff(d[key].values[order])),len(order)-1]
        wt=weights[:,g[order]]
        Y=d.label.values[order]
        pos=(wt*Y).cumsum(1)[:,end];neg=(wt*(1-Y)).cumsum(1)[:,end]
        dp=np.diff(pos,axis=1,prepend=0)
        rec=dp/pos[:,-1,None]
        ap=(rec*pos/np.maximum(1,pos+neg)).sum(1)
        roc=(rec*(1-(neg-.5*np.diff(neg,axis=1,prepend=0))/neg[:,-1,None])).sum(1)
        out.append(np.c_[roc,ap])
    return np.array(out)
point=curves(np.ones((1,n)))[:,0,:]
for i,m in enumerate(names):
    assert np.allclose(point[i],[roc_auc_score(d.label,d[m]),average_precision_score(d.label,d[m])])
a=np.concatenate([curves(rng.multinomial(n,[1/n]*n,40)) for _ in range(50)],axis=1)
records=[]
for i,m in enumerate(names):
    for j,k in enumerate(['auc','ap']):
        records.append([m,k,n,point[i,j],*np.quantile(a[i,:,j],[.025,.975]),point[i,j]-point[0,j],*np.quantile(a[i,:,j]-a[0,:,j],[.025,.975])])
pd.DataFrame(records,columns='method metric blocks estimate lo hi vs_raw d_lo d_hi'.split()).to_csv(OUT/'transfer_ci.csv',index=False)
from monitor import groups
d=pd.read_csv(OUT/'survey_holdout.csv.gz')
d['loss']=(d.pred.clip(0,1)-d.obs)**2
d['ae']=(d.pred.clip(0,1)-d.obs).abs()
d['zero']=d.obs**2
d['mae_zero']=d.obs.abs()
res=[]
for (cap,m),z in d.groupby(['cap','method']):
    r=z.groupby('i')[['loss','ae','zero','mae_zero']].mean()
    diff=(r.loss-r.zero).groupby(groups).agg(['sum','count'])
    ix=rng.integers(0,len(diff),(2000,len(diff)))
    bs=diff['sum'].values[ix].sum(1)/diff['count'].values[ix].sum(1)
    res.append([cap,m,np.sqrt(r.loss.mean()),r.ae.mean(),np.sqrt(r.zero.mean()),r.mae_zero.mean(),r.loss.mean()-r.zero.mean(),*np.quantile(bs,[.025,.975])])
pd.DataFrame(res,columns='cap method rmse mae zero_rmse zero_mae mse_vs_zero lo hi'.split()).to_csv(OUT/'monitor_zero.csv',index=False)


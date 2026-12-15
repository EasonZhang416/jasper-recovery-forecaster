"""Development replay. Spatially disjoint scoring, no held-out feedback."""
from common import *
from scipy.spatial.distance import cdist,pdist
from sklearn.model_selection import GroupKFold
import sys
sys.path.append(str(REPO))
from experiments.visit_budget import solve
p=REPO/'experiments/results/eight_visits'
d=pd.read_csv(p/'patches.csv').merge(pd.read_csv(p/'patch_outcomes.csv'),on='patch_id',validate='1:1').sort_values('patch_id').reset_index(drop=True)
assert not d.unverified.any()
xy=d[['visit_x','visit_y']].to_numpy();cost=d.road_m.to_numpy();y=d.deficit_share.to_numpy();n=len(y)
coords=cdist(xy,xy)
f=d[['early_signal_pct','ndvi_2023_mean','dnbr_mean','risk']];F=((f-f.mean())/f.std()).to_numpy()
G=np.exp(-coords/1800);H=np.exp(-cdist(F,F,'sqeuclidean')/8)
K=.4*G+.4*H+.2
groups=np.array([f'{int(x//2000)}_{int(y//2000)}' for x,y in xy])
def posterior(S):
    if not S:return K.copy(),np.full(n,.25)
    z=K[:,S]@np.linalg.inv(K[np.ix_(S,S)]+.25*np.eye(len(S)))
    return K-z@K[S,:],.25+z@(y[S]-.25)
def choose(ids,k,method,cap,rng):
    # Shared cost cap + gap, static integer optimum or sequential with a feasible completion.
    a=d.iloc[ids]
    base={'severity':a.dnbr_mean,'risk':a.risk,'published':a.proposed,'anomaly':np.linalg.norm(F[ids],axis=1),'random':rng.random(len(ids))}
    if method in base:
        sel=solve(np.asarray(base[method]),xy[ids],cost[ids],k,500,cap)
        return list(ids[sel]) if sel is not None else []
    S=[]
    for step in range(k):
        cov,m=posterior(S);var=cov.diagonal().clip(.0001)
        iv=(cov[ids]**2).sum(0)/(.25+var)
        v={'entropy':var,'coverage':iv,'active':m+.5*np.sqrt(var),
           'boundary':np.sqrt(var)*np.exp(-((m-.5)**2)/.08),
           'diverse':coords[:,S].min(1) if S else d.dnbr_mean.to_numpy(),
           'hybrid':iv/iv.max()+d.risk.to_numpy()-cost/6000}[method]
        ok=ids if not S else ids[coords[np.ix_(ids,S)].min(1)>=500]
        for u in ok[np.argsort(-v[ok],kind='stable')]:
            left=k-len(S)-1;rem=k*cap-cost[S].sum()-cost[u]
            if rem<0:continue
            if left:
                pool=ok[coords[ok,u]>=500]
                if len(pool)<left or np.sort(cost[pool])[:left].sum()>rem:continue
                # Verify cheap greedy completion, otherwise request an exact certificate.
                fill=[]
                for i in pool[np.argsort(cost[pool])]:
                    if not fill or min(coords[i,fill])>=500:fill.append(i)
                    if len(fill)==left:break
                if (len(fill)<left or cost[fill].sum()>rem) and solve(-cost[pool],xy[pool],cost[pool],left,500,rem/left) is None:continue
            S.append(int(u));break
        if len(S)!=step+1:return []
    return S
def main():
    rec=[];rng=np.random.default_rng(514);held=[]
    folds=[(np.arange(n),np.array([],int))]+list(GroupKFold(5).split(xy,groups=groups))
    for fold,(ids,te) in enumerate(folds):
        for cap in [500,1500,3000]:
            for k in ([8] if fold else [4,8,12]):
                for method in 'severity published risk anomaly entropy coverage active boundary diverse hybrid random'.split():
                    for rep in range((50 if fold else 200) if method=='random' else 1):
                        S=choose(ids,k,method,cap,rng)
                        if S:assert len(S)==k and pdist(xy[S]).min()>=500 and cost[S].mean()<=cap+1e-5
                        pred=posterior(S)[1] if S else np.full(n,np.nan)
                        if fold:
                            held.extend((fold,cap,method,rep,i,y[i],pred[i]) for i in te)
                        rec.append(dict(fold=fold,cap=cap,k=k,method=method,rep=rep,count=len(S),hits=d.useful.iloc[S].sum(),mean_cost=cost[S].mean() if S else None,nearest_m=coords[:,S].min(1).mean() if S else None,ids=' '.join(d.patch_id.iloc[S])))
    a=pd.DataFrame(rec);a.to_csv(OUT/'survey_draws.csv.gz',index=False)
    a[a.fold==0].groupby(['cap','k','method'])[['count','hits','mean_cost','nearest_m']].mean().to_csv(OUT/'survey.csv')
    b=pd.DataFrame(held,columns='fold cap method rep i obs pred'.split())
    b['ae']=abs(b.obs-b.pred);b['sq']=b.ae**2
    b.to_csv(OUT/'survey_holdout.csv.gz',index=False)
    r=b.groupby(['cap','method']).agg(mae=('ae','mean'),mse=('sq','mean'),n=('ae','count'))
    r['rmse']=np.sqrt(r.mse);r.to_csv(OUT/'survey_predict.csv')
    z=b.groupby(['cap','method','i']).ae.mean().unstack('method');rows=[]
    for cap,g in z.groupby(level=0):
        for m in g:
            delta=g[m]-g.severity
            tab=delta.groupby(groups).agg(['sum','count'])
            draws=rng.integers(0,len(tab),(2000,len(tab)))
            boot=tab['sum'].values[draws].sum(1)/tab['count'].values[draws].sum(1)
            rows.append([cap,m,delta.mean(),*np.quantile(boot,[.025,.975])])
    pd.DataFrame(rows,columns=['cap','method','mae_vs_severity','lo','hi']).to_csv(OUT/'survey_paired.csv',index=False)
    print('constant .25 MAE',abs(y-.25).mean(),'zero MAE',abs(y).mean())
if __name__=='__main__':main()


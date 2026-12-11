"""Eight training-block perturbations and conditional block intervals on previously studied Chetamon."""
from endpoints import *
def main():
    j,c=clean('jasper'),clean('chetamon');rows=[];inter=[]
    for key in KEYS:
        y=label(j,key,cuts(j,key));yc=label(c,key,cuts(c,key));probs=[]
        rng=np.random.default_rng(38);jg=j[GROUP].unique();cg=c[GROUP].unique()
        for rep in range(8):
            keep=j[GROUP].isin(rng.choice(jg,round(.8*len(jg)),replace=False))
            probs.append(tree(15).fit(j.loc[keep,COMMON],y[keep]).predict_proba(c[COMMON])[:,1])
        probs=np.array(probs)
        # A tied score receives a stable geographic ID tie break.
        flags=np.zeros_like(probs,dtype=bool)
        for i,p in enumerate(probs):flags[i,np.lexsort((c.cell_id,-p))[:round(.25*len(c))]]=True
        p=probs.mean(axis=0);weight=c[GROUP].map
        sample=[]
        for _ in range(500):
            counts=pd.Series(rng.choice(cg,len(cg))).value_counts()
            w=weight(counts).fillna(0)
            if len(np.unique(yc[w>0]))==2:sample.append(roc_auc_score(yc,p,sample_weight=w))
        inter.append(dict(endpoint=key,auc=roc_auc_score(yc,p),lo=np.quantile(sample,.025),hi=np.quantile(sample,.975),ever_top25=flags.any(0).sum(),always_top25=flags.all(0).sum(),median_span=np.median(probs.max(0)-probs.min(0))))
        rows.append(pd.DataFrame(dict(cell_id=c.cell_id,endpoint=key,mean=p,min=probs.min(0),max=probs.max(0),top25_count=flags.sum(0))))
    pd.concat(rows).to_csv(OUT/'cell_stability.csv',index=False);pd.DataFrame(inter).to_csv(OUT/'stability.csv',index=False)
if __name__=='__main__':main()

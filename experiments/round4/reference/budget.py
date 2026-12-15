"""Integer program for equal-budget, spaced, travel-proxy-constrained field surveys."""
import numpy as np,pandas as pd
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix,vstack,csr_matrix
from common import *
def optimize(utility,xy,cost,budget,gap,limit):
    n=len(cost);pairs=cKDTree(xy).query_pairs(gap,output_type='ndarray')
    if len(pairs): pairs=pairs[np.linalg.norm(xy[pairs[:,0]]-xy[pairs[:,1]],axis=1)<gap]
    r=np.repeat(np.arange(len(pairs)),2)
    pairmat=coo_matrix((np.ones(len(r)),(r,pairs.ravel())),shape=(len(pairs),n)).tocsr()
    A=vstack([csr_matrix(np.ones((1,n))),csr_matrix(cost[None,:]),pairmat],format='csr')
    low=np.r_[budget,-np.inf,np.full(len(pairs),-np.inf)]
    high=np.r_[budget,limit,np.ones(len(pairs))]
    sol=milp(-np.asarray(utility,float),integrality=np.ones(n),bounds=Bounds(0,1),constraints=LinearConstraint(A,low,high))
    return None if not sol.success else np.flatnonzero(sol.x>.5)
def main():
    folder=REPO/'experiments/results/eight_visits'
    t=pd.read_csv(folder/'patches.csv');outcomes=pd.read_csv(folder/'patch_outcomes.csv').set_index('patch_id');rows=[]
    for coverage in ['all_reported','inside_latitude_footprint']:
        p=(t if coverage=='all_reported' else t[t.road_covered]).reset_index(drop=True)
        y=outcomes.loc[p.patch_id].useful.to_numpy(int);n=len(y);xy=p[['visit_x','visit_y']].values;cost=p.road_m.values
        for k in [4,8,12]:
            for m in [500,1500,3000]:
                for name,values in [('severity',p.dnbr_mean),('published',p.proposed),('oracle_upper_bound',y)]:
                    sel=optimize(values,xy,cost,k,500,k*m)
                    rows.append(dict(coverage=coverage,n=n,positives=y.sum(),budget=k,max_mean_road_m=m,policy=name,feasible=sel is not None,hits=None if sel is None else y[sel].sum(),mean_road_m=None if sel is None else cost[sel].mean(),ids='' if sel is None else '|'.join(p.patch_id.iloc[sel])))
    pd.DataFrame(rows).to_csv(OUT/'budget.csv',index=False)
if __name__=='__main__':main()


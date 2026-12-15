"""Run against the patched checkout. Optional second argument points to native rebuild."""
from common import *
import sys
sys.path.append(str(REPO))
from experiments.visit_budget import compare
base=REPO/'experiments/results/eight_visits'
a=pd.read_csv(base/'patches.csv');b=pd.read_csv(base/'patch_outcomes.csv')
old=pd.read_csv(base/'budget.csv')
def oracle(w):
    return w[w.policy=='feasible_oracle'].reset_index(drop=True)
if len(sys.argv)>1:
    alt=pd.read_csv(Path(sys.argv[1])/'experiments/results/eight_visits/budget.csv')
    assert list(old.columns)==list(alt.columns)
    changed=~((old==alt)|(old.isna()&alt.isna()))
    print('production budget',changed.any(axis=1).sum(),changed.columns[changed.any()].tolist())
    old.compare(alt).to_csv(OUT/'budget_delta.csv')
x=oracle(compare(a,b,n_random=0))
y=oracle(compare(a.sample(frac=1,random_state=151),b.iloc[::-1],n_random=0))
pd.testing.assert_frame_equal(x,y)
np.testing.assert_array_equal(x.hits,oracle(old).hits)
assert len(x)==24
print('24 exact ties resolved with identical choices under permutation, no hit counts changed')
print('changed selections',sum(x.patch_ids!=oracle(old).patch_ids))
x.to_csv(OUT/'canonical_oracle.csv',index=False)


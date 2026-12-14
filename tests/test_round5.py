import pytest
import numpy as np
from types import SimpleNamespace
from experiments import visit_budget as vb
from experiments.confirmation.freeze import preflight, PreflightError
from test_round4 import _fixture

def scenario(tmp_path):
    plan,rows = _fixture(tmp_path)
    plan = {k: ('reviewed case 01' if v=='fixture' else v) for k,v in plan.items()}
    for r in rows:
        r.update(uri='urn:sha256:'+r['sha256'], availability_evidence='archive 001')
    rows[0]['overlap_with_heldout_ha']=0
    rows[-1]['training_data_cutoff']='2022-09-01'
    return plan,rows

@pytest.mark.parametrize('edit',[{'overlap_with_heldout_ha':x} for x in [None,False,float('nan'),-1,'0']]+[{'overlap_with_heldout_ha':2,'overlap_excluded':'false'},{'uri':''}])
def test_bad_inventory(tmp_path,edit):
    plan,rows=scenario(tmp_path)
    rows[0].update(**edit)
    with pytest.raises(PreflightError):preflight(plan,rows)

def test_cutoff_and_approval(tmp_path):
    plan,rows=scenario(tmp_path)
    a=preflight(plan,rows)
    assert a==preflight(plan,rows[::-1])!=preflight(plan,rows,synthetic=True)
    with pytest.raises(PreflightError):preflight(plan|dict(student_approval=' '),rows)
    del rows[0]['overlap_with_heldout_ha']
    with pytest.raises(PreflightError):preflight(plan,rows)
    rows[0]['overlap_with_heldout_ha']=0
    del rows[-1]['training_data_cutoff']
    with pytest.raises(PreflightError):preflight(plan,rows)

def test_timeout_not_abstention(monkeypatch):
    monkeypatch.setattr(vb,'milp',lambda *a,**kw:SimpleNamespace(success=False,status=1,message='time limit'))
    with pytest.raises(RuntimeError,match='indeterminate'):
        vb.solve_or_abstain([1],np.array([[0.,0.]]),[0],1)

def test_oracle_ties_and_order():
    import pandas as pd
    for ids in [list('edabc'),list('abcde')]:
        p=pd.DataFrame({'patch_id': ids})
        xy=np.array([[ord(i)*500,0] for i in ids],float)
        s=vb.canonical_oracle(p,np.array([i=='e' for i in ids]),xy,np.zeros(5),3,500)
        assert ''.join(p.patch_id.iloc[s])=='abe'


def test_rc4_archive_is_unchanged():
    """The eecbe11 (rc4-candidate) seals, manifests, scores and pre-canonical oracle witnesses stay as archived."""
    import hashlib
    from pathlib import Path
    arc = Path(__file__).resolve().parents[1] / "release" / "archive" / "rc4-eecbe11"
    lines = (arc / "ARCHIVE-SHA256SUMS").read_text().splitlines()
    assert len(lines) >= 10
    for line in lines:
        digest, name = line.split(maxsplit=1)
        assert hashlib.sha256((arc / name).read_bytes()).hexdigest() == digest, name
    assert (arc / "eight_visits" / "SEAL").read_text().strip().startswith("4a5ffe1990fb5047")


def test_budget_oracle_witnesses_only_changed_in_round5():
    """Round 5 may change feasible-oracle witnesses (patch_ids, mean_road_m) but never a hit count or another policy."""
    import pandas as pd
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    old = pd.read_csv(root / "release/archive/rc4-eecbe11/eight_visits/budget.csv")
    new = pd.read_csv(root / "experiments/results/eight_visits/budget.csv")
    assert list(old.columns) == list(new.columns) and len(old) == len(new) == 144
    changed = ~((old == new) | (old.isna() & new.isna()))
    assert set(new[changed.any(axis=1)].policy) <= {"feasible_oracle"}
    assert set(changed.columns[changed.any()]) <= {"patch_ids", "mean_road_m"}
    assert changed.any(axis=1).sum() == 22

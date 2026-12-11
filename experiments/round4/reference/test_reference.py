import copy,hashlib,tempfile,unittest
from pathlib import Path
from freeze import preflight
from replay_integrity import lock_digest,verify_lock,canonical_geometry
class Boundaries(unittest.TestCase):
    def test_lock(self):
        xy={'a':(0,0),'b':(100,0),'c':(500,0)}
        def record(p):return dict(picks=p,seal='S',lock_hash=lock_digest(p,'S'))
        self.assertEqual(verify_lock(record(['a','c']),'S',xy),('a','c'))
        for bad in [record(['a','a']),record(['a','b']),record(['d']),record(['a'])|{'picks':[]},record([])|{'seal':'T'}]:
            with self.assertRaises(ValueError):verify_lock(bad,'S',xy)
    def test_polygon_order_and_hole(self):
        def poly(rings):return {'type':'FeatureCollection','features':[{'type':'Feature','properties':{'patch_id':'A'},'geometry':{'type':'Polygon','coordinates':rings}}]}
        border=[(0,0),(4,0),(4,4),(0,4),(0,0)];hole=[(1,1),(2,1),(2,2),(1,1)]
        self.assertEqual(canonical_geometry(poly([border,hole])),canonical_geometry(poly([border[::-1],hole[::-1]])))
        self.assertNotEqual(canonical_geometry(poly([border,hole])),canonical_geometry(poly([border])))
    def test_freeze(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'synthetic';p.write_bytes(b'x');h=hashlib.sha256(b'x').hexdigest()
            plan={k:'fixture' for k in ['endpoint','patch_rule','horizon','objective','comparison','missingness','uncertainty','student_approval']}
            plan.update(issue_date='2022-10-31',heldout_fire='H',model_sha256=h)
            rows=[dict(role=r,fire=f,path=p,available_on='2022-10-30',availability_evidence='fixture release record',version='v1',sha256=h,target_mature_on='2021-09-30') for r,f in [('training','D'),('issue','H'),('model','D')]]
            self.assertEqual(preflight(plan,rows),preflight(plan,list(reversed(rows))))
            later_model=copy.deepcopy(rows);later_model[-1]['available_on']='2026-12-10'
            with self.assertRaises(ValueError):preflight(plan,later_model)
            later_model[-1]['training_data_cutoff']='2022-10-31'
            self.assertTrue(preflight(plan|{'mode':'historical_replay'},later_model))
            with self.assertRaises(ValueError):preflight(plan|{'mode':'archived_forecast'},later_model)
            later_model[-1]['training_data_cutoff']='2025-10-31'
            with self.assertRaises(ValueError):preflight(plan,later_model)
            for edits in [dict(fire='H'),dict(role='outcome'),dict(available_on='2023-01-01'),dict(target_mature_on='2023-01-01'),dict(sha256='0'*64)]:
                mutated=copy.deepcopy(rows);mutated[0].update(edits)
                with self.assertRaises(ValueError):preflight(plan,mutated)
if __name__=='__main__':unittest.main()

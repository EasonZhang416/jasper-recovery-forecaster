"""Run after applying visits.patch to a disposable checkout. Never uses new-fire outcomes."""
import argparse,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
from shapely.geometry import shape
def main():
    parser=argparse.ArgumentParser();parser.add_argument('checkout',type=Path);repo=parser.parse_args().checkout.resolve()
    def call(*args,success=True):
        proc=subprocess.run([sys.executable,'-m','experiments.dated_replay',*map(str,args)],cwd=repo,capture_output=True,text=True)
        if (proc.returncode==0)!=success:raise AssertionError(proc.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp);issue=base/'issue';later=base/'later';hidden=base/'hidden';run=base/'run'
        call('prepare','--issue-dir',issue,'--outcome-dir',later);later.rename(hidden);call('issue','--issue-dir',issue,'--run',run)
        key=json.loads((run/'issue_manifest.json').read_text())['picks']['severity_only'][0];p=base/'choice.json';p.write_text(json.dumps({'picks':[key]}))
        call('lock','--run',run,'--judge',p);call('lock','--run',run,'--judge',p,success=False);lock=run/'judge_lock.json';original=lock.read_bytes()
        lock.write_text(json.dumps(json.loads(original)|{'picks':[]}));hidden.rename(later)
        call('score','--run',run,'--outcome-dir',later,success=False);lock.write_bytes(original);call('score','--run',run,'--outcome-dir',later)
        print('absent-outcome issue, exclusive lock, edited record rejection, valid reveal passed')
    src=json.loads((repo/'experiments/results/eight_visits/patches.geojson').read_text())
    published=json.loads((repo/'site/data/eight_visits_issue.json').read_text()); by={p['patch_id']:p for p in published['patches']}
    holes=0
    for f in src['features']:
        a=shape(f['geometry']);b=shape(by[f['properties']['patch_id']]['geometry'])
        assert a.geom_type==b.geom_type and len(a.interiors)==len(b.interiors)
        assert a.exterior.is_ccw and b.exterior.is_ccw
        assert not any(h.is_ccw for h in b.interiors)
        # Published coordinate precision is intentionally limited.
        assert a.hausdorff_distance(b)<0.00001;holes+=bool(a.interiors)
    print('site export topology preserved for',len(by),'polygons including',holes,'with holes')
if __name__=='__main__':main()

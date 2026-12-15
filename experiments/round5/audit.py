"""Provenance and comparison evidence. Optional arguments described in REPRODUCE.md."""
from common import *
import hashlib,json,sys,subprocess
import zipfile
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
def dif(a,b,key=''):
    if isinstance(a,dict) and isinstance(b,dict):
        for i in sorted(set(a)|set(b)):yield from dif(a.get(i,'<missing>'),b.get(i,'<missing>'),key+'.'+i)
    elif isinstance(a,list) and isinstance(b,list):
        if len(a)!=len(b):yield key+'.length',len(a),len(b)
        for i,(aa,bb) in enumerate(zip(a,b)):yield from dif(aa,bb,key+'['+str(i)+']')
    elif a!=b:yield key,a,b
def diffjson(p,q,name):
    rows=list(dif(read(p),read(q)))
    df=pd.DataFrame(rows,columns=['field','reference','rerun'])
    df.to_csv(OUT/(name+'.csv'),index=False)
    if rows:
        numeric=pd.to_numeric(df['reference'],errors='coerce')-pd.to_numeric(df['rerun'],errors='coerce')
        print(name,len(rows),'max abs',numeric.abs().max(),'other',numeric.isna().sum())
    else:print(name,'identical')
def main(base):
    expected=REPO/'experiments/round4'
    m=pd.read_csv(expected/'package-inventory.csv')
    files={p.relative_to(PACKAGE).as_posix():p for p in PACKAGE.rglob('*') if p.is_file()}
    missing=set(m.relative_package_path)-files.keys()
    extras=files.keys()-set(m.relative_package_path)
    print('inventory',len(m),'missing',len(missing),'extras',len(extras))
    m['current']=[sha(files[x]) if x in files else '' for x in m.relative_package_path]
    print('changed',(m.current!=m.sha256).sum())
    m.to_csv(OUT/'inventory.csv',index=False)
    if len(sys.argv)>2:
        z=Path(sys.argv[2]);print('previous zip',sha(z))
        with zipfile.ZipFile(z) as archive:
            entries=archive.namelist();print('archive',len(entries),'equal',sum((expected/x).is_file() and (expected/x).read_bytes()==archive.read(x) for x in entries))
    for p in sorted((REPO/'data/derived/v3').iterdir()):
        q=base/'native/data/derived/v3'/p.name
        if q.exists():
            print(p.name,sha(p)==sha(q))
            if p.name=='VERSION.json':diffjson(p,q,'native_delta')
    for p in sorted((base/'reprod4').glob('*.json')):
        diffjson(base/'pr4/experiments/results/followups'/p.name,p,p.stem+'_delta')
    meta={}
    for directory in ['repo','pr4','pr6']:
        g=base/directory
        git=lambda *args:subprocess.check_output(['git','-C',str(g),*args],text=True).strip()
        meta[directory]={'sha':git('rev-parse','HEAD'),'tree':git('rev-parse','HEAD^{tree}'),'base':git('merge-base','HEAD','eecbe11'),'claims':len(read(g/'release/claims.json')['claims'])}
    meta['branches']=git('branch','-r','--format=%(refname:short) %(objectname)').splitlines()
    meta['PR']=[{k:r.get(k) for k in ['number','state','merged_at','title','html_url']}|{'head':r['head']['sha']} for r in read(base/'prs.json')]
    meta['live']=read(base/'deploy.json')
    meta['tags']=read(base/'tags.json');meta['releases']=read(base/'releases.json')
    (OUT/'versions.json').write_text(json.dumps(meta,indent=1))
    z=read(base/'browser/site-checks.json');z.pop('text',None)
    (OUT/'live-browser.json').write_text(json.dumps(z,indent=1))
    if '--full' in sys.argv:
        for name in ['report','eight_visits_issue','eight_visits_reveal']:
            diffjson(REPO/f'site/data/{name}.json',base/f'full/site/data/{name}.json',name+'_delta')
if __name__=='__main__':main(Path(sys.argv[1]))


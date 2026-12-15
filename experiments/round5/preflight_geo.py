"""Incident polygons and issue-window catalogue metadata ONLY. No asset URLs or outcome searches."""
from common import *
import json,hashlib,sys,subprocess,rasterio
from pyproj import Transformer
from shapely.geometry import shape,mapping
from shapely.ops import transform
from rasterio.features import rasterize
from rasterio.transform import from_origin
from urllib.parse import urlencode
src=REPO/'experiments/round4/results/bc-incident-outlines.geojson'
features=json.loads(src.read_text())['features']
project=Transformer.from_crs(4326,3005,always_xy=True).transform
geo={f['properties']['FIRE_NUMBER']:shape(f['geometry']) for f in features}
a,b=[transform(project,geo[id]).buffer(0) for id in ['K20637','K21001']]
x,y,u,v=a.bounds;x=np.floor(x/100)*100;v=np.ceil(v/100)*100
dim=(int(np.ceil((v-y)/100)),int(np.ceil((u-x)/100)))
tr=from_origin(x,v,100,100)
def mask(g,touch):return rasterize([mapping(g)],out_shape=dim,transform=tr,all_touched=touch,dtype='uint8')
source=mask(a,False);results=[]
for gap in [0,600,1200]:
    block=b.buffer(gap)
    allowed=source*(1-mask(block,True))
    assert not np.any(allowed&mask(b,True))
    f=OUT/f'train_allowed_{gap}m.tif'
    with rasterio.open(f,'w',driver='GTiff',transform=tr,width=dim[1],height=dim[0],crs='EPSG:3005',count=1,dtype='uint8',compress='deflate') as dest:dest.write(allowed,1)
    results.append([gap,a.intersection(block).area/1e4,int(source.sum()-allowed.sum()),int(allowed.sum()),hashlib.sha256(f.read_bytes()).hexdigest()])
pd.DataFrame(results,columns=['buffer_m','intersection_ha','excluded_centres','training_centres','sha256']).to_csv(OUT/'exclusion.csv',index=False)
plan={'status':'DRAFT_NO_OUTCOMES','heldout_fire':'K21001','mode':'historical_replay','issue_date':'2022-10-31','training_fire_candidates':['K20637'],'target_mature_by':'2022-10-31','cohort':'100m fixed grid, prefire forest and initial severity only','window':'Aug 15 through Sep 30','evaluation':'paired S minus N, block means and matched-pair means both required','secondary':'year-4 control deficit, same K and cost as severity','inputs_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'student_approval':None}
(OUT/'design.draft.json').write_text(json.dumps(plan,indent=2))
if '--catalog' in sys.argv:
    rows=[]
    # Candidate comparison uses a coarse regional box for White Rock Lake, no fire labels inferred.
    for fire,bb in [('K21001',geo['K21001'].bounds),('White Rock Lake region',(-119.98,50.21,-119.47,50.63))]:
        for y in [2020,2021,2022]:
            for coll in ['landsat-c2-l2','sentinel-2-l2a']:
                interval=f'{y}-08-15T00:00:00Z/{y}-09-30T23:59:59Z'
                assert y<=2022
                url='https://planetarycomputer.microsoft.com/api/stac/v1/search?'+urlencode(dict(collections=coll,bbox=','.join(map(str,bb)),datetime=interval,limit=250,fields='id,properties.datetime,properties.eo:cloud_cover'))
                doc=json.loads(subprocess.check_output(['curl','-fsSL','--retry','2','--max-time','50',url]))
                assert not any(l['rel']=='next' for l in doc['links'])
                for f in doc['features']:
                    rows.append([fire,coll,y,f['id'],f['properties']['datetime'],f['properties'].get('eo:cloud_cover')])
                pd.DataFrame(rows,columns=['region','collection','year','item','date','scene_cloud_pct']).to_csv(OUT/'catalog.csv',index=False)


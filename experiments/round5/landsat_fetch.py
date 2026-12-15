"""Download only Jasper development scenes. Use the public Planetary Computer STAC API."""
import json,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
ROOT=Path(sys.argv[1]); ROOT.mkdir(exist_ok=True,parents=True)
def request(url):
    return json.loads(subprocess.check_output(['curl','-fsSL','--retry','2','--retry-delay','25','--max-time','50',url]))
def catalogue(year):
    file=ROOT/f'ls{year}.json'
    if not file.exists():
        params={'collections':'landsat-c2-l2','bbox':'-118.13,52.61,-117.80,52.97','datetime':f'{year}-08-15T00:00:00Z/{year}-09-30T23:59:59Z','limit':60}
        doc=request('https://planetarycomputer.microsoft.com/api/stac/v1/search?'+urlencode(params))
        file.write_text(json.dumps(doc))
    return json.loads(file.read_text())['features']
from urllib.parse import urlsplit,parse_qs
TOKEN=None
def sign(url):
    global TOKEN
    if TOKEN:return url+"?"+TOKEN
    signed=request("https://planetarycomputer.microsoft.com/api/sas/v1/sign?"+urlencode({"href":url}))["href"]
    q=urlsplit(signed).query
    if parse_qs(q).get("sr")==["c"]:TOKEN=q
    return signed
def crop(pair):
    item,band=pair
    dest=ROOT/(item['id']+'_'+band+'.tif')
    if dest.exists():return
    url=item['assets'][band]['href']
    try:
        signed=sign(url)
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY=2,GDAL_HTTP_TIMEOUT=40,GDAL_HTTP_RETRY_DELAY=1):
            with rasterio.open(signed) as src:
                bb=transform_bounds('EPSG:32611',src.crs,423000,5828000,447000,5871000)
                w=from_bounds(*bb,transform=src.transform).round_offsets().round_lengths()
                arr=src.read(1,window=w,boundless=True,fill_value=0)
                with rasterio.open(dest.with_suffix('.part'),'w',driver='GTiff',width=arr.shape[1],height=arr.shape[0],count=1,dtype=arr.dtype,transform=src.window_transform(w),crs=src.crs,compress='deflate') as out:out.write(arr,1)
        dest.with_suffix('.part').replace(dest);print('OK',dest.name,flush=True)
    except Exception as e:
        print('unavailable',dest.name,type(e).__name__,str(e).split('?')[0][:80],flush=True)
if __name__=='__main__':
    dates=['20230902','20240904','20260918','20230910','20240819','20260825']
    items=[i for y in [2023,2024,2026] for i in catalogue(y) if i['id'].split('_')[2]=='045023' and i['id'].split('_')[3] in dates]
    if "--container" in sys.argv:TOKEN=request("https://planetarycomputer.microsoft.com/api/sas/v1/token/landsateuwest/landsat-c2")["token"]
    jobs=[(item,band) for item in items for band in ['qa_pixel','nir08','swir22','red','qa_radsat']]
    if '--probe' in sys.argv:jobs=jobs[:1]
    with ThreadPoolExecutor(1) as pool:list(pool.map(crop,jobs))

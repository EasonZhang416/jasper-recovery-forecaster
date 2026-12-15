from common import *
import json,rasterio,sys,base64
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
sys.path.append(str(REPO))
from tests.packs import pack
w,h=220,407
j=data('jasper')
j['x']=((j.x_utm-423890)/100).astype(int);j['y']=((5869570-j.y_utm)/100).astype(int)
r=pack('risk');ids=pack('priority')['cell_id']
assert len(set(ids))==len(ids)
j['model']=j.cell_id.map(dict(zip(ids,r['ratio_pred'])))
print('oof observation pack check',np.nanmax(abs(j.cell_id.map(dict(zip(ids,r['ratio_obs'])))-j.ratio)))
d=j.set_index('cell_id').join(pd.read_csv(OUT/'landsat_cells.csv.gz',index_col=0))
d['LS']=(d.rawnbr2026-d.rawnbr2024)/(d.rawnbr2023-d.rawnbr2024).where(d.rawnbr2023-d.rawnbr2024>.1)
d['error']=d.model-d.ratio;d['delta']=d.ratio-d.LS
def read(name):
    f=next((PACKAGE/'data').glob(name))
    with rasterio.open(f) as ds:
        assert ds.crs.to_epsg()==32611
        win=from_bounds(423840,5828920,445840,5869620,ds.transform)
        return ds.read(1,window=win,out_shape=(h,w),masked=True,resampling=Resampling.average).filled(np.nan)
def encode(a,factor):
    return base64.b64encode(np.nan_to_num(np.rint(a*factor),nan=-32768).astype('<i2').tobytes()).decode()
z=read('terrain/dem_elevation*.tif');assert np.isfinite(z).all()
layers={'z':encode(z,1)}
for y in range(2023,2027):
    a=read(f'sentinel2/s2_ndvi_{y}_*.tif')
    print('median cell deviation',y,np.nanmedian(abs(a[d.y,d.x]-d[f'ndvi_{y}'])))
    layers[str(y)]=encode(a,1000)
for col in ['ratio','error','delta']:
    a=np.full((h,w),np.nan);a[d.y,d.x]=d[col];layers[col]=encode(a,1000)
allpairs={};stats={};checks=[]
for name in ['S2','Landsat','dual','balanced','dual_start','dual_history']:
    a=pd.read_csv(OUT/('cross_'+name+'.csv'));a=a.iloc[np.argsort(abs(a.ratio-a.ratio.mean()))]
    allpairs[name]=a[['north_id','south_id']].values.tolist()
    for key in ['ratio','LR','plac']:
        b=a.dropna(subset=[key]); g=b.groupby('block')[key].agg(['sum','count','mean'])
        rows=[]
        for equal in [False,True]:
            ix=np.random.default_rng(42).integers(0,len(g),(2000,len(g)))
            sums=g['mean' if equal else 'sum'].values;counts=np.ones(len(g)) if equal else g['count'].values
            bs=sums[ix].sum(1)/counts[ix].sum(1)
            v=sums.sum()/counts.sum()
            rows.append([v,*np.quantile(bs,[.025,.975]),len(g),len(b)])
            drop=(sums.sum()-sums)/(counts.sum()-counts)
            checks.append([name,key,equal,v,*np.quantile(bs,[.025,.975]),drop.min(),drop.max(),g['count'].max()/len(b)])
        stats[name+key]=rows
pd.DataFrame(checks,columns='design metric equal_block estimate lo hi omit_min omit_max largest_share'.split()).to_csv(OUT/'influence.csv',index=False)
cells=d.loc[np.unique(np.concatenate(list(allpairs.values())).ravel()),['x','y','ratio','LS','model','lat','lon','slope_deg','plac' if 'plac' in d else 'ndvi_2022','ndvi_2019']].copy()
cells.iloc[:,8]=cells.iloc[:,8]-cells.iloc[:,9]
C=json.loads(cells.iloc[:,:9].to_json(orient='index',double_precision=6))
C={k:list(v.values()) for k,v in C.items()}
for n in allpairs:
    for i,jj in allpairs[n]:assert all(x is not None for x in C[str(i)]+C[str(jj)])
p={'cells':C,'pairs':allpairs,'stats':stats,'maps':layers}
(ROOT/'Slope-Lab.html').write_text((ROOT/'viewer.html.in').read_text().replace('__DATA__',json.dumps(p,allow_nan=False,separators=(',',':'))))


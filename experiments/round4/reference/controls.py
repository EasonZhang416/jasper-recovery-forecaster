"""Rebuild outside-forest reference eligibility from rasters. Keeps the retrospective fire boundary explicit."""
import json,warnings
import numpy as np,pandas as pd,rasterio
from rasterio.features import rasterize
from rasterio.warp import transform_geom,reproject,Resampling
from scipy.ndimage import distance_transform_edt
from common import *
def main():
    src=PACKAGE/'data';s2=src/'sentinel2'
    def optical(v,y):
        with rasterio.open(next(s2.glob(f's2_{v}_{y}_*.tif'))) as ds:return ds.read(1)
    with rasterio.open(next(s2.glob('s2_ndvi_2023*.tif'))) as ds:tr,shape,crs=ds.transform,ds.shape,ds.crs
    h,w=shape;H,W=h//5,w//5
    def pixels(a):return a[:H*5,:W*5].reshape(H,5,W,5).transpose(0,2,1,3).reshape(H,W,25)
    def avg(a):return np.nanmean(pixels(a),axis=2)
    geo=json.load(open(next((src/'perimeter').glob('*.geojson'))))
    inside=rasterize([transform_geom(4326,crs,f['geometry']) for f in geo['features']],out_shape=shape,transform=tr).astype(bool)
    far=pixels(distance_transform_edt(~inside)*20).min(2)>=300
    with rasterio.open(next((src/'landcover').glob('*.tif'))) as ds:wc=ds.read(1)
    forest=avg((wc[:2*h,:2*w]==10).reshape(h,2,w,2).mean((1,3)))>=.7
    def terrain(name,sim):
        with rasterio.open(next((src/'terrain').glob(name+'_*tif'))) as ds:
            a=np.full(shape,np.nan,dtype='f4');reproject(ds.read(1),a,src_transform=ds.transform,src_crs=ds.crs,dst_transform=tr,dst_crs=crs,resampling=sim,src_nodata=ds.nodata,dst_nodata=np.nan)
        return a
    el=avg(terrain('dem_elevation',Resampling.bilinear));sl=avg(terrain('slope_deg',Resampling.bilinear))
    asp=terrain('aspect_deg',Resampling.nearest);aa=np.radians(np.where(asp>=0,asp,np.nan));a=np.degrees(np.arctan2(avg(np.sin(aa)),avg(np.cos(aa))))%360
    direction=np.select([sl<5,(a>=315)|(a<45),a<135,a<225],['flat','N','E','S'],'W')
    start=optical('ndvi',2023);end=optical('ndvi',2026)
    initial=far&forest&(np.isfinite(pixels(start)).sum(2)>=20)
    end_ok=np.isfinite(pixels(end)).sum(2)>=20
    def table(mask):
        return pd.DataFrame(dict(e=np.floor(el[mask]/200),a=direction[mask],before=avg(start)[mask],after=np.where(end_ok,avg(end),np.nan)[mask]))
    d=data('jasper');d['e']=np.floor(d.elevation_m/200);d['a']=d.aspect_class
    ctr=table(initial);p=d[['cell_id','sev','deficit','pre','year2']].copy()
    for field in ['before','after']:
        full=ctr.dropna(subset=[field]); ea=full.groupby(['e','a'])[field].agg(['size','median']); e=full.groupby('e')[field].median()
        v=[];fb=[0,0,0]
        for key in zip(d.e,d.a):
            if key in ea.index and ea.loc[key,'size']>=30: val=ea.loc[key,'median'];fb[0]+=1
            elif key[0] in e:val=e[key[0]];fb[1]+=1
            else:val=full[field].median();fb[2]+=1
            v.append(val)
        p[field]=v;print('fallback exact/elevation/global',field,fb)
    p['alternate']=p.pre-p.year2+p.after-p.before
    flip=label(p,'deficit',cuts(p,'deficit'))!=label(p,'alternate',cuts(p,'alternate'))
    print('controls spatial and prefire QA / with 2026 QA / packaged',len(ctr),ctr.after.notna().sum(),len(pd.read_csv(src/'jasper_100m_control_cells.csv')))
    print('deficit median shift, max abs, labels switched',np.median(p.alternate-p.deficit),max(abs(p.alternate-p.deficit)),int(flip.sum()))
    p[['cell_id','alternate']].to_csv(OUT/'alternative_control.csv',index=False)
if __name__=='__main__':
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='Mean of empty slice');main()


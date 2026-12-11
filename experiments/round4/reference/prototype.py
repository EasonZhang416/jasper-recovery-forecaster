"""Build a standalone evidence viewer from the supplied DEM, satellite index rasters and field experiment."""
import base64,io,json,sys
import numpy as np,pandas as pd,rasterio
from rasterio.windows import Window
from PIL import Image
from common import *
sys.path.insert(0,str(REPO))
from experiments.challengers import match_aspects
def main():
    d=data('jasper');pairs=match_aspects(d,extra=('clear_obs_2024',.5))
    d=d.set_index('cell_id');rows=[];source=PACKAGE/'data'
    panels=[pairs.iloc[(pairs.ratio_diff-pairs.ratio_diff.mean()).abs().argmin()],pairs[pairs.ratio_diff<0].iloc[0]]
    for e in panels:
        n,s=d.loc[e.north_id],d.loc[e.south_id];x=np.linspace(n.x_utm,s.x_utm,61);y=np.linspace(n.y_utm,s.y_utm,61)
        with rasterio.open(next((source/'terrain').glob('dem_elevation*.tif'))) as dem:z=[round(float(a[0]),1) for a in dem.sample(zip(x,y))]
        tiles={}
        mesh_colors={}
        for year in [2023,2024,2026]:
            with rasterio.open(next((source/'sentinel2').glob(f's2_ndvi_{year}_*.tif'))) as ds:
                rr,cc=ds.index((x[0]+x[-1])/2,(y[0]+y[-1])/2);size=int(max(48,np.ceil(max(np.ptp(x),np.ptp(y))/20)+28));row=rr-size//2;col=cc-size//2
                a=ds.read(1,window=Window(col,row,size,size),boundless=True,fill_value=np.nan)
                anchors=np.array([[52,47,49],[155,104,79],[231,211,164],[130,178,121],[26,91,75]])
                rgb=np.stack([np.interp(np.nan_to_num(a),[-.2,0,.22,.48,.8],anchors[:,i]) for i in range(3)],axis=2);rgb[~np.isfinite(a)]=[210,209,206]
                indices=np.linspace(0,size-1,25).round().astype(int)
                mesh_colors[year]=rgb[np.ix_(indices,indices)].astype('uint8').reshape(-1,3).tolist()
                mesh_xy=[ds.xy(row+int(i),col+int(j)) for i in indices for j in indices]
                buf=io.BytesIO();Image.fromarray(rgb.astype('uint8')).save(buf,format='PNG');tiles[year]='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
                positions=[[(xx-ds.transform.c)/20-col,(ds.transform.f-yy)/20-row] for xx,yy in [(x[0],y[0]),(x[-1],y[-1])]]
        with rasterio.open(next((source/'terrain').glob('dem_elevation*.tif'))) as dem:
            heights=np.array([float(v[0]) for v in dem.sample(mesh_xy)])
            if not np.isfinite(heights).all() or (heights==dem.nodata).any():
                raise ValueError('incomplete DEM surface for selected pair')
        mesh=dict(indices=indices.tolist(),heights=np.round(heights,1).tolist(),colors=mesh_colors)
        rows.append(dict(mesh=mesh,north=int(e.north_id),south=int(e.south_id),gap=float(e.ratio_diff),days=int(n.clear_obs_2024),dist=round(float(np.hypot(np.ptp(x),np.ptp(y)))),elev=z,tiles=tiles,size=size,points=positions))
    picks=pd.read_csv(OUT/'inspect_picks.csv').query('fire=="chetamon" and year==2026')
    payload=dict(pairs=rows,picks=picks[['method','id','x','y','road','share','n']].to_dict('records'))
    (ROOT/'Field-evidence.html').write_text((ROOT/'viewer.template.html').read_text().replace('__EVIDENCE__',json.dumps(payload,allow_nan=False)))
if __name__=='__main__':main()


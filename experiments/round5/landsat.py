"""Independent Landsat check on S2-selected pairs. No new wildfire outcomes."""
from common import *
import json,sys,rasterio,hashlib,warnings
from rasterio.warp import reproject,Resampling
sys.path.append(str(REPO))
from experiments.challengers import block_ci
root=Path(sys.argv[1])
j=data('jasper').set_index('cell_id')
src=PACKAGE/'data/terrain'
records=[];estimates=[];archive=[]
for y in [2023,2024,2026]:
    items=json.loads((root/f'ls{y}.json').read_text())['features']
    for item in sorted(items,key=lambda i:i['id'].split('_')[3]):
        prefix=item['id'];bands={}
        if not (root/(prefix+'_qa_pixel.tif')).exists(): continue
        for b in ['qa_pixel','qa_radsat','nir08','swir22','red']:
            f=root/(prefix+'_'+b+'.tif')
            if not f.exists():break
            with rasterio.open(f) as ds:
                assert ds.crs.to_epsg()==32611
                if bands:assert ds.transform==tr
                tr=ds.transform;bands[b]=ds.read(1)
                archive.append([prefix,b,hashlib.sha256(bands[b].tobytes()).hexdigest(),str(tr)[:60].replace('\n',' ')])
        if len(bands)!=5:continue
        def terrain(name):
            with rasterio.open(next(src.glob(name+'_deg*.tif'))) as ds:
                z=np.full_like(bands[b],np.nan,dtype=float)
                reproject(rasterio.band(ds,1),z,dst_transform=tr,dst_crs='EPSG:32611',resampling=Resampling.nearest)
                return np.deg2rad(z)
        slope,aspect=terrain('slope'),terrain('aspect')
        az=np.deg2rad(item['properties']['view:sun_azimuth']);zen=np.deg2rad(90-item['properties']['view:sun_elevation'])
        cos0=np.cos(slope)*np.cos(zen)
        illum=cos0+np.sin(slope)*np.sin(zen)*np.cos(az-aspect)
        valid=(bands['qa_pixel']&63==0)&(bands['qa_radsat']==0)
        r,c=rasterio.transform.rowcol(tr,j.x_utm,j.y_utm)
        loc=(r[:,None]+np.repeat([-1,0,1],3),c[:,None]+np.tile([-1,0,1],3))
        sample=lambda a:a[loc]
        ok=sample(valid);x=sample(illum);cs=sample(cos0)
        signal={b:sample(bands[b])*.0000275-.2 for b in ['nir08','swir22','red']}
        for a in signal.values():ok &= (a>0)&(a<1)
        for mode in ['raw','sunlit','scsc']:
            mask=ok.copy()
            if mode!='raw':mask&=(x>.2)
            v={}
            for b,a in signal.items():
                m,h=np.polyfit(x[ok & (x>.2)],a[ok & (x>.2)],1)
                C=h/m if m>0 and h>0 else np.nan
                if mode=='scsc' and np.isfinite(C):
                    a=a*(cs+C)/np.maximum(x+C,.001)
                v[b]=np.where(mask,a,np.nan)
                if mode=='scsc':records.append([prefix,b,np.degrees(az),90-np.degrees(zen),m,h,C,np.isfinite(C)])
            for ix,b in [('nbr','swir22'),('ndvi','red')]:
                a=(v['nir08']-v[b])/(v['nir08']+v[b])
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore')
                    j[f'{mode}_{ix}_{prefix.split("_")[3]}']=np.where(mask.sum(1)>=6,np.nanmean(a,axis=1),np.nan)
pd.DataFrame(records,columns='scene band azimuth elevation slope intercept C corrected'.split()).to_csv(OUT/'illumination.csv',index=False)
pd.DataFrame(archive,columns='scene band array_sha256 affine'.split()).to_csv(OUT/'scenes.csv',index=False)
summary=[]
for mode in ['raw','sunlit','scsc']:
    for ix in ['nbr','ndvi']:
        for y in [2023,2024,2026]:
            cols=sorted(a for a in j if a.startswith(f'{mode}_{ix}_{y}'))
            j[f'{mode}{ix}{y}']=j[cols].mean(axis=1)
            a=j[f'{mode}{ix}{y}'];ref=j[f'{ix}_{y}']
            summary.append([mode,ix,y,a.count(),a.corr(ref),(a-ref).mean(),(a-ref).abs().median()])
pd.DataFrame(summary,columns='mode index year n r bias medae'.split()).to_csv(OUT/'sensor_agreement.csv',index=False)
for design in ['clear','history','forest','optimal']:
    z=pd.read_csv(OUT/f'pairs_{design}.csv')
    for mode in ['raw','sunlit','scsc']:
        def val(y,ix='nbr'):return j[f'{mode}{ix}{y}']
        D=val(2023)-val(2024)
        for endpoint,a,ref in [('shock',D,j.burn/1000),('ratio',(val(2026)-val(2024))/D.where(D>.1),j.ratio),('future',val(2026),j.future_nbr),('NDVIchange',val(2026,'ndvi')-val(2023,'ndvi'),j.year2-j.pre)]:
            m=z.assign(diff=z.north_id.map(a)-z.south_id.map(a),s2=z.north_id.map(ref)-z.south_id.map(ref)).dropna(subset=['diff','s2'])
            if len(m)<3:continue
            estimates.append(dict(design=design,mode=mode,endpoint=endpoint,sentinel_same=m.s2.mean(),corr_pair=m.s2.corr(m['diff']),**block_ci(m,'diff',2000)))
pd.DataFrame(estimates).to_csv(OUT/'sensor_pairs.csv',index=False)
j.filter(regex='^(raw|sunlit|scsc)').to_csv(OUT/'landsat_cells.csv.gz')


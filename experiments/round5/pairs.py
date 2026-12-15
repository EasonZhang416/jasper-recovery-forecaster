from common import *
import sys
sys.path.append(str(REPO))
from experiments.challengers import match_aspects,block_ci
from scipy.optimize import linear_sum_assignment
from upstream.heat_load import heat_load_eq1
import statsmodels.api as sm
def optimal(d,cal):
    rows=[]
    for (b,sev),g in d.dropna(subset=list(cal)).groupby([GROUP,'severity_class_cfs']):
        n=g[g.aspect_class=='N'];s=g[g.aspect_class=='S']
        if not len(n)*len(s):continue
        x=n[list(cal)].to_numpy();y=s[list(cal)].to_numpy()
        dist=np.abs(x[:,None,:]-y[None,:,:])/np.array(list(cal.values()))
        u=np.linalg.norm(dist,axis=2)
        # A lost match costs more than the entire possible within-block distance.
        M=(len(n)+1)*np.sqrt(len(cal))
        r,c=linear_sum_assignment(np.c_[np.where(dist.max(axis=2)<=1+1e-10,u,3*M),np.full((len(n),len(n)),M)])
        rows.extend((b,n.cell_id.iloc[i],s.cell_id.iloc[j]) for i,j in zip(r,c) if j<len(s))
    return pd.DataFrame(rows,columns=['block','north_id','south_id'])
def run():
    d=data('jasper')
    d['plac']=d.ndvi_2022-d.ndvi_2019
    d['prior']=d[['nbr_'+str(y) for y in range(2019,2024)]].mean(axis=1)
    d['ratio5']=(d.future_nbr-d.nbrpost)/(d.prior-d.nbrpost).where(d.prior-d.nbrpost>.1)
    d['gain']=d.future_nbr-d.nbrpost
    d['ndvi_delta']=d.year2-d.pre
    d['greener']=-d.deficit
    d['evergreen']=d.scanfi2020_pine_share
    d['logseed']=np.log1p(d.seed)
    cal=dict(pre=.05,elevation_m=100,slope_deg=5,burn=75,clear_obs_2024=.5)
    pairs={'greedy':match_aspects(d),'clear':match_aspects(d,extra=('clear_obs_2024',.5)),'optimal':optimal(d,cal),
           'history':optimal(d,dict(cal,nbrpre=.05,prior=.05,prefire_ndvi_trend_per_yr=.01)),
           'forest':optimal(d,dict(cal,nbrpre=.05,evergreen=.15,scanfi2020_age_years=20)),
           'views':optimal(d,dict(cal,nbrpre=.05,clear_obs_2026=.5,clear_obs_2023=.5))}
    table=[];df=d.set_index('cell_id')
    for mode,z in pairs.items():
        assert len(set(z.north_id)|set(z.south_id))==2*len(z)
        a=df.loc[z.north_id].reset_index();b=df.loc[z.south_id].reset_index()
        for v in 'ratio ratio5 future_nbr gain ndvi_delta greener plac nbrpre nbrpost burn pre prior evergreen elevation_m slope_deg clear_obs_2026'.split():z[v]=a[v]-b[v]
        z['forest']=np.select([(a.evergreen>.5)&(b.evergreen>.5),(a.evergreen<=.5)&(b.evergreen<=.5)],['pine','other'],'mixed_or_missing')
        z['slope']=(a.slope_deg+b.slope_deg)/2
        z['region']=np.where(a.y_utm>=d.y_utm.median(),'upper','lower')
        z.to_csv(OUT/('pairs_'+mode+'.csv'),index=False)
        for v in z.select_dtypes('number').columns:
            if v.endswith('_id') or v.endswith('_diff') or v in ['block','slope']:continue
            for sub,mask in [('all',z.ratio.notna()),('pine',z.forest=='pine'),('other',z.forest=='other'),('steep',z.slope>=20),('gentle',z.slope<20),('upper',z.region=='upper'),('lower',z.region=='lower')]:
                if sub!='all' and v!='ratio':continue
                m=z[mask].dropna(subset=[v])
                if len(m)<2:continue
                g=m.groupby('block')[v].mean()
                table.append(dict(design=mode,variable=v,sub=sub,positive_blocks=(g>0).sum(),equal_block=g.mean(),**block_ci(m,v,2000)))
    pd.DataFrame(table).to_csv(OUT/'pairs.csv',index=False)
    S,A=np.meshgrid(np.deg2rad([3,10,25,45,65]),np.deg2rad(np.arange(360)));L=np.deg2rad(52.8)
    F=np.abs(np.pi-np.abs(A-np.deg2rad(225)))
    expected=np.exp(-1.467+1.582*np.cos(L)*np.cos(S)-1.5*np.cos(F)*np.sin(S)*np.sin(L)-.262*np.sin(L)*np.sin(S)+.607*np.sin(F)*np.sin(S))
    print('max Eq1 error',np.max(abs(expected-heat_load_eq1(np.rad2deg(S),np.rad2deg(A),52.8))))
    cols=['logseed','heat','pre','burn','elevation_m','slope_deg','topographic_wetness_index','evergreen']
    d=d.dropna(subset=cols+['nbrpre','nbrpost','future_nbr','clear_obs_2024','clear_obs_2026']).copy()
    d['negative_post']=-d.nbrpost;d['D']=d.nbrpre-d.nbrpost
    d['gain_over_fixed']=d.gain/d.D.mean()
    d['remainder']=d.ratio-d.gain_over_fixed
    rt=[]
    for spec in ['base','block_QA','start','curved']:
        x=d[cols].copy()
        if spec!='base': x[['clear_obs_2024','clear_obs_2026']]=d[['clear_obs_2024','clear_obs_2026']]
        if spec in ['start','curved']:x['nbrpost']=d.nbrpost
        if spec=='curved':
            x['post2']=d.nbrpost**2;x['D2']=d.D**2;x['postD']=d.nbrpost*d.D
        x=(x-x.mean())/x.std()
        if spec!='base':x=pd.concat([x,pd.get_dummies(d[GROUP],drop_first=True,dtype=float)],axis=1)
        X=sm.add_constant(x)
        for v in 'ratio gain negative_post future_nbr gain_over_fixed remainder greener'.split():
            fit=sm.OLS(d[v],X).fit(cov_type='cluster',cov_kwds={'groups':d[GROUP]})
            rt.append(dict(spec=spec,y=v,n=len(d),beta=fit.params.logseed,se=fit.bse.logseed))
    pd.DataFrame(rt).to_csv(OUT/'seed_identity.csv',index=False)
if __name__=='__main__':run()


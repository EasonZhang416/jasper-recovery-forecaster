"""Map actual audit splits and block-averaged out-of-fold residuals by stable forest-cell ID."""
import json,sys
import numpy as np,pandas as pd
from scipy.spatial import cKDTree
from PIL import Image,ImageDraw,ImageFont
from common import REPO,OUT
sys.path.insert(0,str(REPO/'tests'))
from packs import pack
def main():
    d=pd.read_csv(REPO/'experiments/results/folds.csv')
    risk=pack('risk');ids=pack('priority')['cell_id'].astype(int)
    scores=pd.DataFrame(dict(cell_id=ids,p=risk['p_main'],y=risk['label']))
    d=d.merge(scores,on='cell_id',validate='one_to_one');assert len(d)==27456 and d[['p','y']].notna().all().all()
    xy=d[['x_utm','y_utm']].values;bands=np.searchsorted(np.quantile(xy[:,1],[.2,.4,.6,.8]),xy[:,1],side='right')
    test=bands==2; dist=cKDTree(xy[test]).query(xy)[0]; excluded=(~test)&(dist<1200)
    residual=(d.y-d.p).groupby(d.block).transform('mean')
    palette=['#3c6474','#ce7a5a','#84bdac','#b49bcc','#d6b262','#737b49','#6095bd','#b36b80','#8c815f','#a2b4be']
    img=Image.new('RGB',(1120,830),'#ffffff');draw=ImageDraw.Draw(img)
    def font(size):
        for name in ['Arial.ttf','DejaVuSans.ttf','/System/Library/Fonts/Supplemental/Arial.ttf']:
            try:return ImageFont.truetype(name,size)
            except OSError:pass
        return ImageFont.load_default(size=size)
    def text(x,y,s,size=16):draw.text((x,y),s,font=font(size),fill='#193c3b')
    text(30,22,'Where the model was tested',35);text(30,72,'Jasper 2024 fire  ·  27,456 labelled 100 m cells  ·  north is up',20)
    titles=['Published spatial folds','Buffered geographic test','Errors after prediction']
    for i,t in enumerate(titles):text(28+365*i,126,t,23)
    dx=xy[:,0]-xy[:,0].min();dy=xy[:,1].max()-xy[:,1];scale=520/max(dy);side=max(1,round(100*scale))
    for i in range(3):
        left=45+i*365;top=184
        for j in range(len(d)):
            x=round(left+dx[j]*scale);y=round(top+dy[j]*scale)
            if i==0:col=palette[int(d.fold.iat[j])]
            elif i==1:col='#b54c34' if test[j] else '#ddc17a' if excluded[j] else '#829e96'
            else:
                v=residual.iat[j];amt=min(1,abs(v)/.15);end=[178,62,42] if v>0 else [42,103,146]
                col=tuple(round((1-amt)*240+amt*e) for e in end)
            draw.rectangle((x,y,x+side,y+side),fill=col)
        draw.line((left,719,left+5000*scale,719),fill='#193c3b',width=3);text(left,723,'5 km',13)
    text(28,761,'10 grouped folds; colours identify folds.',14)
    text(393,758,'Red: held out. Gold: <1,200 m buffer.',14);text(393,780,'Green: training. One of five strips shown.',14)
    text(758,758,'Block mean of observed label − risk.',14);text(758,780,'Red: underprediction. Blue: overprediction.',14);text(758,802,'Scale saturates at ±0.15.',13)
    img.save(OUT/'spatial-validation.png')
    print('middle strip test, excluded, training',sum(test),sum(excluded),sum(~(test|excluded)))
if __name__=='__main__':main()

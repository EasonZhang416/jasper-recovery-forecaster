"""Produce a compact, offline, executable reading of the frozen tables."""
import nbformat as nb
from pathlib import Path
from nbclient import NotebookClient
intro=nb.v4.new_markdown_cell
cell=nb.v4.new_code_cell
book=nb.v4.new_notebook(cells=[
intro('# Jasper · testing the slope story\nInternal AI-assisted analysis. Run from the kit root. This reanalyses saved evidence. The upstream experiments are in the adjacent scripts.'),
cell("""import numpy as np, pandas as pd
from pathlib import Path
R=Path('results')
table=lambda f:pd.read_csv(R/(f+'.csv'))
table('influence').query("metric=='LR'").round(4)"""),
intro('## Who gets one vote?\nUse the same 542 pairs. Change the resampling unit and the aggregation separately.'),
cell("""a=table('cross_S2')
g=a.groupby('block').LR.agg(['sum','count','mean'])
w=np.random.default_rng(42).integers(0,len(g),(2000,len(g)))
p=g['sum'].values[w].sum(1)/g['count'].values[w].sum(1)
b=g['mean'].values[w].mean(1)
assert len(a)==542 and np.quantile(p,.025)>0>np.quantile(b,.025)
pd.DataFrame({'pair': [a.LR.mean(),*np.quantile(p,[.025,.975])], 'block':[g['mean'].mean(),*np.quantile(b,[.025,.975])]},index=['mean','lower','upper'])"""),
intro('## Does score adjustment provide a new ranking?'),
cell("""t=table('transfer').query('severity==-1').set_index('method')
assert np.allclose(t.constant+t.miscalibration-t.discrimination,t.brier)
assert abs(t.loc['raw','auc']-t.loc['raw_prior25','auc'])<1e-10
t[['auc','ap','brier','intercept','slope','flagged']].round(4)"""),
intro('## Did eight visits add value?'),
cell("""display(table('survey').query('k==8').pivot(index='method',columns='cap',values='hits'))
table('monitor_zero').query("method=='coverage'").round(4)"""),
intro('## Where are intervals even estimable?'),
cell("""table('forecast').query("method=='severity'")[['fire','origin','h','covered','width','interval_score']]""")])
NotebookClient(book,kernel_name='python3',timeout=90).execute()
nb.write(book,'Evidence.ipynb')


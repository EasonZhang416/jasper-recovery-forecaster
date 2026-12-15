"""Extra evidence for an existing release comparison. Never upgrades a failed gate."""
import sys,json,subprocess,os
from pathlib import Path
from audit import diffjson,dif,read
import numpy as np,pandas as pd
repo=Path(os.environ['JASPER_REPO'])
sys.path.append(str(repo))
from tests.packs import pack
def main():
    ref=repo/'site/data';build=Path(sys.argv[1]).resolve()
    status=subprocess.run([sys.executable,'-m','release.compare_build','compare',str(ref),str(build),'--strict'],cwd=repo)
    changed=pd.DataFrame(list(dif(read(ref/'report.json'),read(build/'report.json'))),columns=['key','from','to'])
    r=pack('risk',ref);s=pack('risk',build)
    diffs={k:int(np.sum(~np.isclose(r[k],s[k],rtol=0,atol=0,equal_nan=True))) for k in r}
    print('strict exit',status.returncode,'changed array values',diffs)
    print('report',len(changed))
    if len(changed):
        print(changed.key.map(lambda k:'.'.join(k.split('.')[1:3])).value_counts().to_string())
    # If even one principal score or other field moves, escalate for independent review.
    allowed=('.classifier.rf.','.regressor.rf.','.transfer.class_rf.','.transfer.reg_rf.')
    extra=[k for k in changed.key if not k.startswith(allowed)]
    if extra or any(v for k,v in diffs.items() if k!='p_rf'):
        print('Additional differences',extra);return 2
    return status.returncode
if __name__=='__main__':raise SystemExit(main())

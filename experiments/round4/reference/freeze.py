"""Preflight a student-approved confirmatory specification using local development/issue assets only."""
import hashlib,json,re
from datetime import date
from pathlib import Path
def preflight(plan,inputs):
    required=('heldout_fire','issue_date','endpoint','patch_rule','horizon','objective','comparison','missingness','uncertainty','student_approval','model_sha256')
    if any(not plan.get(k) for k in required):raise ValueError('incomplete protocol')
    issue=date.fromisoformat(plan['issue_date'])
    mode=plan.get('mode','historical_replay')
    if mode not in ('historical_replay','archived_forecast'):raise ValueError('unknown prediction vintage')
    if not re.fullmatch('[0-9a-f]{64}',plan['model_sha256']):raise ValueError('missing model digest')
    if not inputs or not {'training','issue','model'}<={x['role'] for x in inputs}:raise ValueError('incomplete inventory')
    for row in inputs:
        if row['role'] not in ('training','issue','model'):raise ValueError('future material in input inventory')
        if row['role']=='training' and row['fire']==plan['heldout_fire']:raise ValueError('heldout in development')
        if row['role']=='issue' and row['fire']!=plan['heldout_fire']:raise ValueError('wrong issue universe')
        if not row.get('version') or not row.get('availability_evidence'):raise ValueError('historical availability missing')
        available=date.fromisoformat(row['available_on'])
        if row['role']!='model' or mode=='archived_forecast':
            if available>issue:raise ValueError('asset released too late')
        elif available>issue and not row.get('training_data_cutoff'):
            raise ValueError('later replay model missing its training cutoff')
        elif row.get('training_data_cutoff') and date.fromisoformat(row['training_data_cutoff'])>issue:
            raise ValueError('replay model used later data')
        if row['role']=='training' and date.fromisoformat(row['target_mature_on'])>issue:raise ValueError('immature training target')
        actual=hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()
        if actual!=row['sha256'] or (row['role']=='model' and actual!=plan['model_sha256']):raise ValueError('asset digest mismatch')
    inventory=[{k:v for k,v in row.items() if k!='path'} for row in inputs]
    envelope={'plan':plan,'inputs':sorted(inventory,key=lambda r:(r['role'],r['fire'],r['sha256']))}
    return hashlib.sha256(json.dumps(envelope,sort_keys=True,separators=(',',':')).encode()).hexdigest()


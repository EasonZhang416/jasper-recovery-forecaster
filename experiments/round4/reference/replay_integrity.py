"""Canonical GeoJSON for this grid-polygon release, plus an independently checkable judge record."""
import hashlib,json
from pathlib import Path
from shapely.geometry import shape,mapping
from shapely import normalize
def canonical_geometry(document):
    result=dict(document)
    result['features']=[dict(f,geometry=mapping(normalize(shape(f['geometry'])))) for f in document['features']]
    result['features'].sort(key=lambda f:f['properties']['patch_id'])
    return json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def lock_digest(ids,seal):
    data=json.dumps({'picks':ids,'seal':seal},sort_keys=True,separators=(',',':'),ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()
def verify_lock(record,seal,xy,budget=8,gap=500):
    from math import dist
    ids=record['picks']
    if record['seal']!=seal or record['lock_hash']!=lock_digest(ids,seal):raise ValueError('lock evidence mismatch')
    if len(ids)>budget or len(set(ids))!=len(ids) or any(i not in xy for i in ids):raise ValueError('invalid selection')
    if any(dist(xy[i],xy[j])<gap for k,i in enumerate(ids) for j in ids[k+1:]):raise ValueError('spacing violation')
    return tuple(ids)


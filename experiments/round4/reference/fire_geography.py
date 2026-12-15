"""Metadata-only overlap check, using incident outlines; no remotely sensed outcome is read."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import transform
def inspect(path):
    rows=json.loads(path.read_text())['features']
    assert {r['properties']['FIRE_NUMBER'] for r in rows}=={'K20637','K21001'} and len(rows)==2
    project=Transformer.from_crs(4326,3005,always_xy=True).transform
    polys=[transform(project,shape(r['geometry'])).buffer(0) for r in rows]
    return {'records':[dict(r['properties'],load_date_utc=datetime.fromtimestamp(r['properties']['LOAD_DATE']/1000,timezone.utc).date().isoformat()) for r in rows],
            'projection':'EPSG:3005','intersection_ha':polys[0].intersection(polys[1]).area/10000,'boundary_distance_m':polys[0].distance(polys[1])}
if __name__=='__main__':print(json.dumps(inspect(Path(sys.argv[1])),indent=2))

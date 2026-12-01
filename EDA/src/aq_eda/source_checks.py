from pathlib import Path
import zipfile,io,json,hashlib
from inputs import input_archives
import eccodes as ec,duckdb,pandas as pd,numpy as np
R=Path(__file__).resolve().parents[2];rows=[];c=duckdb.connect();c.execute("SET memory_limit='1GB'")
s=pd.read_csv(R/'data/openaq_in_pk_stations.csv');site=s.iloc[0]
# Read first native GRIB message straight from each nested ZIP without expanding annual grids.
for archive in input_archives():
 with zipfile.ZipFile(archive) as outer:
  for member in outer.namelist():
   if 'era5_wind_data' not in member:continue
   with outer.open(member) as stream:
    # Nested ZIP central-directory access needs seekable storage. The compressed nested annual archive is temporary.
    import tempfile,shutil
    with tempfile.TemporaryFile() as tmp:
     shutil.copyfileobj(stream,tmp);tmp.seek(0)
     with zipfile.ZipFile(tmp) as inner:
      names=inner.namelist()
      for name in names:
       if not name.endswith('.grib'):continue
       with inner.open(name) as g:
        prefix=g.read(16)
        if prefix[:4]!=b'GRIB':continue
        size=int.from_bytes(prefix[8:16],'big') if prefix[7]==2 else int.from_bytes(prefix[4:7],'big')
        message=prefix+g.read(size-16);gid=ec.codes_new_from_message(message)
        keys=['shortName','units','dataDate','dataTime','stepType','startStep','endStep','Ni','Nj','iDirectionIncrementInDegrees','jDirectionIncrementInDegrees']
        row={'archive':archive.name,'member':member,'grib':name}
        for k in keys:
         try:row[k]=ec.codes_get(gid,k)
         except:row[k]=None
        nearest=ec.codes_grib_find_nearest(gid,float(site.latitude),float(site.longitude))[0];row.update({f'nearest_{k}':v for k,v in nearest.items()});row['location_id']=int(site.location_id)
        time=pd.to_datetime(str(row['dataDate'])+str(row['dataTime']).zfill(4),format='%Y%m%d%H%M')
        param=row['shortName'];param={'10u':'u10','10v':'v10','100u':'u100','100v':'v100'}.get(param,param)
        if param in ['u10','v10','u100','v100']:
         vals=c.execute(f"SELECT {param} FROM read_parquet(?) WHERE location_id=? AND time=?",[str(R/'data/era5_station_winds.parquet'),int(site.location_id),time]).fetchall()
         row['derived_value']=vals[0][0] if vals else None;row['absolute_difference']=abs(row['derived_value']-nearest['value']) if vals else None
        rows.append(row);ec.codes_release(gid)
pd.DataFrame(rows).to_csv(R/'outputs/tables/era5_original_validation.csv',index=False)
# Actual hashes of every extracted input, not the handoff's unverified hashes.
hashes=[]
for p in sorted((R/'data/raw').iterdir()):
 h=hashlib.sha256()
 with p.open('rb') as f:
  while b:=f.read(8*1024*1024):h.update(b)
 hashes.append({'file':p.name,'bytes':p.stat().st_size,'sha256':h.hexdigest()})
(R/'outputs/manifests/input_hashes.json').write_text(json.dumps(hashes,indent=2))

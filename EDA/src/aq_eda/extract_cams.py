from pathlib import Path
import pandas as pd,numpy as np,xarray as xr,cfgrib,warnings
warnings.filterwarnings('ignore',category=FutureWarning)
R=Path(__file__).resolve().parents[2]
s=pd.read_csv(R/'data/openaq_in_pk_stations.csv');s=s[s.latitude.between(27.5,34)&s.longitude.between(69,78)].reset_index(drop=True)
for f in sorted((R/'data').glob('cams*.grib')):
 out=R/'data'/(f.stem+'_stations.parquet')
 if out.exists():continue
 ds=xr.open_dataset(f,engine='cfgrib',backend_kwargs={'indexpath':str(f)+'.idx'})
 print(f.name,dict(ds.sizes),[(k,v.attrs.get('units')) for k,v in ds.data_vars.items()],flush=True)
 pts=ds.sel(latitude=xr.DataArray(s.latitude.values,dims='station'),longitude=xr.DataArray(s.longitude.values,dims='station'),method='nearest')
 d=pts.to_dataframe().reset_index();d['location_id']=d.station.map(s.location_id.to_dict())
 for k in ['pm2p5','pm10']:
  if k in d:d[k+'_ugm3']=d[k]*1e9
 keep=[k for k in ['time','location_id','latitude','longitude','pm2p5_ugm3','pm10_ugm3','aod550'] if k in d]
 d[keep].to_parquet(out,index=False);ds.close();print('Saved',out.name,len(d),flush=True)

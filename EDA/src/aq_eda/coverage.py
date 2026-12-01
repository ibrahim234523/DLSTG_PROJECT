# %% [markdown]
# Source inventory, PAQI coverage and FIRMS
#
# What observations are supplied? The archive inventory records every supplied member and its byte count. PAQI is a NASA harmonization redistribution of low-cost IQAir monitors; OpenAQ aggregates providers. These are not automatically independent networks. ERA5 and CAMS are gridded reanalysis. FIRMS records detection pixels. Separate OGD and MERRA-2 files are absent from all five supplied archives. CPCB and Hawanama availability must be checked as provider names, not assumed separate files.
# %%
from pathlib import Path
import pandas as pd,numpy as np,json,matplotlib.pyplot as plt
from IPython.display import display,Image
R=Path.cwd();O=R/'outputs/tables'
manifest=pd.DataFrame(json.loads((R/'outputs/manifests/archive_inventory.json').read_text()));print(manifest.to_string(index=False))
s=pd.read_csv(R/'data/openaq_in_pk_stations.csv');print(s.groupby(['country','provider','is_monitor']).size().to_string())
for country,g in s.groupby('country'):plt.scatter(g.longitude,g.latitude,s=8,alpha=.5,label=country,c={'IN':'#d97706','PK':'#0f766e'}[country])
plt.plot([69,78,78,69,69],[27.5,27.5,34,34,27.5],c='black',label='Exploratory box');plt.xlabel('Longitude');plt.ylabel('Latitude');plt.legend();plt.title('Supplied OpenAQ metadata; does not prove active PM2.5 coverage');plt.tight_layout();plt.savefig(O/'inventory_map.png',dpi=180);plt.close();display(Image(filename=str(O/'inventory_map.png')))
# %% [markdown]
# How continuous are the PAQI records?
#
# Count observed UTC hours against expected lifespan hours and full calendar months. Null-free transformed data can still contain long outages. No imputation is used.
# %%
p=pd.read_csv(R/'data/paqi_2023_2026.csv',dtype={'site_id':str});p['time']=pd.to_datetime(p.datetime,utc=True);print('Rows',len(p),'sites',p.site_id.nunique(),'range',p.time.min(),p.time.max(),'duplicate site/time',p.duplicated(['site_id','time']).sum());print(p.pm25.describe(percentiles=[.01,.5,.95,.99]).to_string())
ps=p.groupby('site_id').agg(first=('time','min'),last=('time','max'),observations=('time','nunique'),lat=('lat','first'),lon=('lon','first'));ps['expected_hours']=(ps['last']-ps['first']).dt.total_seconds()/3600+1;ps['completeness']=ps.observations/ps.expected_hours;ps.to_csv(O/'paqi_station_coverage.csv')
month=p.groupby(['site_id',p.time.dt.strftime('%Y-%m')]).time.nunique().unstack(fill_value=0);month=month.div(pd.Series(pd.to_datetime(month.columns).days_in_month*24,index=month.columns),axis=1);month.to_csv(O/'paqi_monthly_completeness.csv');plt.figure(figsize=(12,7));plt.imshow(month,aspect='auto',vmin=0,vmax=1);plt.colorbar(label='Fraction of UTC month');plt.xticks(range(0,len(month.columns),3),month.columns[::3],rotation=60);plt.ylabel('PAQI site');plt.title('PAQI missing hours before imputation');plt.tight_layout();plt.savefig(O/'paqi_coverage.png',dpi=180);plt.close();display(Image(filename=str(O/'paqi_coverage.png')))
# %% [markdown]
# What satellite activity is observed?
#
# Six country/year files cover 2023–2025. Parse HHMM as zero-padded UTC. Class and confidence summaries include all detections. Vegetation type zero is a classification, not proof of crop burning, and the number of pixels is not the number of fires.
# %%
parts=[]
for path in sorted((R/'data').glob('viirs*.csv')):
 f=pd.read_csv(path,dtype={'acq_time':str});f['country']=path.stem.split('_')[-1];f['time']=pd.to_datetime(f.acq_date+' '+f.acq_time.str.zfill(4),format='%Y-%m-%d %H%M',utc=True);parts.append(f)
f=pd.concat(parts,ignore_index=True);print('Detection pixels',len(f),'range',f.time.min(),f.time.max());counts=f.groupby(['country','type','confidence']).size().rename('detections');counts.to_csv(O/'firms_types_confidence.csv');print(counts.to_string());monthly=f[f.type.eq(0)].groupby(['country',f.time.dt.strftime('%Y-%m')]).size().rename('detections');monthly.to_csv(O/'firms_monthly_vegetation.csv');monthly.unstack(0).plot(figsize=(12,4));plt.ylabel('Vegetation detection pixels');plt.title('All supplied FIRMS data; counts do not measure emissions');plt.tight_layout();plt.savefig(O/'fire_seasonality.png',dpi=180);plt.close();display(Image(filename=str(O/'fire_seasonality.png')))

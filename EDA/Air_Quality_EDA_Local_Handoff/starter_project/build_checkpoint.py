from pathlib import Path
import json,io,contextlib,traceback,html
ROOT=Path(__file__).resolve().parent
cells=[]
def md(s): cells.append({'cell_type':'markdown','metadata':{},'source':s.splitlines(True)})
def code(s): cells.append({'cell_type':'code','metadata':{},'source':s.splitlines(True),'execution_count':None,'outputs':[]})
md('''# Punjab–Delhi air quality: data coverage and first findings

Executed checkpoint 1. This notebook analyses the complete accessible PAQI CSV, the OpenAQ station inventory, and all six FIRMS annual country files. OpenAQ measurements, ERA5 weather and CAMS integration are pending. It does not claim to be the completed project EDA.

We first establish what observations exist, distinguish inventory from measured coverage, and examine pollution and fire patterns separately. Source audit counts are not substituted for computed results. The working regional box (27.5–34°N, 69–78°E) is an exploratory selection including Delhi, not an administrative or validated airshed boundary.
''')
code('''import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
import json
ROOT=Path.cwd()
if not (ROOT/'data').exists(): ROOT=ROOT.parent
OUT=ROOT/'results'; OUT.mkdir(exist_ok=True)
plt.rcParams.update({'figure.figsize':(11,5),'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':130})
def save(name):
    plt.tight_layout(); plt.savefig(OUT/(name+'.png')); plt.close()
def region(lat,lon): return lat.between(27.5,34)&lon.between(69,78)
stations=pd.read_csv(ROOT/'data/openaq_in_pk_stations.csv')
p=pd.read_csv(ROOT/'data/paqi_2023_2026.csv',dtype={'site_id':str})
p['time']=pd.to_datetime(p.datetime,utc=True)
p['regional']=region(p.lat,p.lon)
print('OpenAQ inventory rows:',len(stations))
print('PAQI rows:',len(p),'sites:',p.site_id.nunique(),'period:',p.time.min(),p.time.max())
''')
md('''## 1. What does the station inventory cover?

OpenAQ metadata includes stations that may have stopped reporting before the study period. Counts below are inventory counts, not counts of usable PM2.5 stations. Metadata does not establish PM2.5 availability or hourly completeness.
''')
code('''stations['regional']=region(stations.latitude,stations.longitude)
inv=stations.groupby(['country','is_monitor'],dropna=False).size().rename('inventory_stations').reset_index()
inv.to_csv(OUT/'openaq_inventory.csv',index=False)
print(inv.to_string(index=False))
print('Regional inventory:',stations.groupby(['country','regional']).size().to_string())
print('Missing locality fraction:',stations.locality.isna().mean())
for country,color in [('IN','#d97706'),('PK','#0f766e')]:
 s=stations[stations.country.eq(country)]
 plt.scatter(s.longitude,s.latitude,s=12,alpha=.55,label=country,c=color)
plt.xlabel('Longitude');plt.ylabel('Latitude');plt.title('OpenAQ station inventory: coordinates, not verified PM2.5 coverage');plt.legend();save('01_station_inventory')
''')
md('''## 2. How complete and consistent are PAQI observations?

The CSV conversion removed source missing-value sentinels. No null values therefore does not mean complete hourly coverage. We calculate both coverage within each site's observed lifespan and coverage against the common dataset window. Quality flags describe observations; no extreme values are automatically deleted.
''')
code('''q={'rows':len(p),'sites':p.site_id.nunique(),'duplicate_site_times':int(p.duplicated(['site_id','time']).sum()),'null_pm25':int(p.pm25.isna().sum()),'negative_pm25':int((p.pm25<0).sum()),'zero_pm25':int((p.pm25==0).sum()),'over_1000_pm25':int((p.pm25>1000).sum()),'invalid_coordinates':int((~p.lat.between(-90,90)|~p.lon.between(-180,180)).sum())}
print(json.dumps(q,indent=2))
(OUT/'paqi_quality.json').write_text(json.dumps(q,indent=2))
ps=p.sort_values(['site_id','time']).copy()
ps['gap_hours']=ps.groupby('site_id').time.diff().dt.total_seconds()/3600
print('Gaps over 24 hours:',int((ps.gap_hours>24).sum()))
coverage=p.groupby('site_id').agg(first=('time','min'),last=('time','max'),rows=('time','size'),unique_hours=('time','nunique'),lat=('lat','first'),lon=('lon','first'),median_pm25=('pm25','median'))
coverage['expected_lifespan_hours']=(coverage['last']-coverage['first']).dt.total_seconds()/3600+1
coverage['lifespan_completeness']=coverage.unique_hours/coverage.expected_lifespan_hours
coverage['common_window_completeness']=coverage.unique_hours/((p.time.max()-p.time.min()).total_seconds()/3600+1)
coverage.to_csv(OUT/'paqi_station_coverage.csv')
print(coverage[['rows','lifespan_completeness','common_window_completeness']].describe().to_string())
p['month']=p.time.dt.strftime('%Y-%m')
monthly=p.groupby(['site_id','month']).time.nunique().unstack(fill_value=0)
expected=pd.Series(pd.to_datetime(monthly.columns).days_in_month*24,index=monthly.columns)
monthly=monthly.div(expected,axis=1)
plt.figure(figsize=(13,9));plt.imshow(monthly.sort_index().values,aspect='auto',vmin=0,vmax=1,cmap='YlGnBu');plt.colorbar(label='Fraction of calendar-month hours observed');plt.xticks(range(0,len(monthly.columns),3),monthly.columns[::3],rotation=60);plt.ylabel('Sites (sorted identifier)');plt.title('PAQI monthly completeness: absent observations remain visible');save('02_paqi_coverage')
active=p.groupby('month').site_id.nunique();active.to_csv(OUT/'paqi_active_sites.csv')
active.plot(marker='o',color='#0f766e');plt.ylabel('Sites with observations');plt.title('Changing PAQI station participation');save('03_paqi_active_sites')
''')
md('''## 3. What pollution patterns can we describe?

The following distributions retain extreme readings. Regional time summaries first calculate a daily mean per station, then give each reporting station equal weight. This is an available-network description: changing station participation can affect trends. 2026 is partial and must not be compared as a complete year. A fixed-panel trend analysis and source quality reconciliation are still required.
''')
code('''p['year']=p.time.dt.year
summary=p.groupby('year').pm25.agg(['count','median','mean','max'])
summary.to_csv(OUT/'paqi_year_summary.csv');print(summary.to_string())
print('PM2.5 quantiles:',p.pm25.quantile([0,.01,.25,.5,.75,.95,.99,1]).to_string())
plt.hist(p.loc[p.pm25.ge(0),'pm25'],bins=120,color='#0f766e');plt.yscale('log');plt.xlabel('PM2.5 (µg/m³)');plt.ylabel('Observations (log scale)');plt.title('PAQI recorded PM2.5 distribution: all sites');save('04_pm25_distribution')
r=p[p.regional].copy();r['date']=r.time.dt.floor('D')
daily=r.groupby(['site_id','date']).agg(pm25=('pm25','mean'),hours=('time','nunique')).reset_index()
# A stated exploratory requirement, not a regulatory completeness criterion.
daily=daily[daily.hours>=18]
regional=daily.groupby('date').agg(pm25=('pm25','mean'),stations=('site_id','nunique'))
regional.to_csv(OUT/'regional_daily_pm25.csv')
fig,ax=plt.subplots(2,1,figsize=(12,7),sharex=True)
ax[0].plot(regional.index,regional.pm25,lw=.8,c='#0f766e');ax[0].set_ylabel('PM2.5 (µg/m³)');ax[0].set_title('Regional available-network daily mean (≥18 observed hours per station-day)')
ax[1].plot(regional.index,regional.stations,c='#64748b');ax[1].set_ylabel('Contributing stations');save('05_regional_daily')
r['pkt_hour']=r.time.dt.tz_convert('Asia/Karachi').dt.hour
profile=r.groupby(['site_id','pkt_hour']).pm25.mean().groupby('pkt_hour').agg(['mean','median'])
profile.to_csv(OUT/'regional_hour_profile.csv');profile['mean'].plot(marker='o',color='#0f766e');plt.xlabel('Hour in Pakistan local time');plt.ylabel('PM2.5 (µg/m³)');plt.title('Regional PAQI daily cycle: equal station weighting');save('06_local_daily_cycle')
''')
md('''## 4. What fire observations are available?

FIRMS rows are satellite detection pixels, not unique fires, burned area, confirmed crop-burning events or emissions. We inspect all types before separately summarizing presumed vegetation fires. Zero detections is not evidence of zero burning. These plots do not establish a causal link with PM2.5.
''')
code('''parts=[]
for f in sorted((ROOT/'data').glob('viirs*.csv')):
 d=pd.read_csv(f,dtype={'acq_time':str});d['source_file']=f.name;d['country']=f.stem.split('_')[-1];parts.append(d)
fires=pd.concat(parts,ignore_index=True)
fires['time']=pd.to_datetime(fires.acq_date+' '+fires.acq_time.str.zfill(4),format='%Y-%m-%d %H%M',utc=True)
fires['regional']=region(fires.latitude,fires.longitude)
print('Fire detections:',len(fires),'period:',fires.time.min(),fires.time.max())
counts=fires.groupby(['country','type','confidence']).size().rename('detections').reset_index();counts.to_csv(OUT/'firms_types_confidence.csv',index=False);print(counts.to_string(index=False))
fires['month']=fires.time.dt.strftime('%Y-%m')
fmonth=fires[fires.type.eq(0)].groupby(['month','country']).agg(detections=('type','size'),frp_sum=('frp','sum')).reset_index();fmonth.to_csv(OUT/'firms_monthly_vegetation.csv',index=False)
fmonth.pivot(index='month',columns='country',values='detections').plot();plt.ylabel('Detected pixels');plt.title('Presumed vegetation-fire detections by country');save('07_fires_monthly')
regfires=fires[fires.regional&fires.type.eq(0)]
# Deterministic thinning is for rendering only; summaries above use all rows.
for country,color in [('India','#d97706'),('Pakistan','#0f766e')]:
 s=regfires[regfires.country.eq(country)].iloc[::max(1,len(regfires)//20000)]
 plt.scatter(s.longitude,s.latitude,s=2,alpha=.2,c=color,label=country)
plt.xlabel('Longitude');plt.ylabel('Latitude');plt.legend();plt.title('Regional presumed vegetation-fire detections (display thinning only)');save('08_fires_map')
print('Regional presumed vegetation detections:',len(regfires))
''')
md('''## 5. Interpretation and remaining work

This checkpoint establishes inventory coverage, PAQI completeness and descriptive pollution patterns, and the available FIRMS detections. It does not yet establish a usable cross-border station panel, duplicated PAQI/OpenAQ readings, weather relationships, wind-dependent graph structure, CAMS agreement or forecast feasibility.

Next: acquire OpenAQ measurements and ERA5 station tables; reconcile sensors and units; deduplicate overlapping networks; establish the common region and period; validate station-weather joins; examine station-pair relationships and wind regimes; construct lagged fire features; compare CAMS at compatible temporal resolution; report data availability at 24/48/72-hour horizons. Preserve temporal train/test boundaries and forecast-time feature availability.

Sources: the linked team Drive collection and current Project Proposal. Files were downloaded unchanged. The source audit is background documentation; numerical tables here are computed from the downloaded files.
''')
ns={};index=0
for c in cells:
 if c['cell_type']!='code': continue
 index+=1;c['execution_count']=index
 buf=io.StringIO()
 with contextlib.redirect_stdout(buf):
  try: exec(''.join(c['source']),ns)
  except Exception:
   traceback.print_exc(file=buf);c['outputs'].append({'output_type':'error','ename':'ExecutionError','evalue':'See execution log','traceback':buf.getvalue().splitlines()});raise
 c['outputs'].append({'output_type':'stream','name':'stdout','text':buf.getvalue().splitlines(True)})
nb={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3'}},'cells':cells}
(ROOT/'notebooks/01_coverage_pollution_fires_executed.ipynb').write_text(json.dumps(nb,indent=1))
sections=[]
for c in cells:
 if c['cell_type']=='markdown': sections.append('<pre class="prose">'+html.escape(''.join(c['source']))+'</pre>')
 else:
  for o in c['outputs']: sections.append('<pre>'+html.escape(''.join(o.get('text',[])))+'</pre>')
for f in sorted((ROOT/'results').glob('*.png')): sections.append('<figure><img src="results/'+f.name+'"><figcaption>'+html.escape(f.stem)+'</figcaption></figure>')
(ROOT/'checkpoint_report.html').write_text('<!doctype html><meta charset="utf-8"><title>Air quality EDA checkpoint 1</title><style>body{max-width:1100px;margin:40px auto;font:16px system-ui;color:#163047;padding:20px}pre{white-space:pre-wrap;background:#f2f6f8;padding:20px;overflow:auto}.prose{font:17px/1.6 system-ui;background:white}img{width:100%}figure{margin:40px 0}</style>'+''.join(sections))
print('Executed notebook and checkpoint report saved.')

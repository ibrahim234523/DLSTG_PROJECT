# %% [markdown]
# Validation, sensitivity and study design
#
# Question → evidence → interpretation → project implication. All summaries use local supplied files. The working rectangle is a reproducible exploratory domain, not a validated airshed boundary. Broader and narrower rectangles test dependence on its choice. Missing hours remain missing.
# %%
from pathlib import Path
import json,hashlib,zipfile,io
import numpy as np,pandas as pd,duckdb,matplotlib.pyplot as plt
R=Path.cwd();O=R/'outputs/tables';c=duckdb.connect();c.execute("SET memory_limit='2GB'");c.execute('SET threads=2');c.execute("SET TimeZone='UTC'")
for name,file in [('pm','openaq_pm25.parquet'),('h','regional_hourly_pm25.parquet'),('w','era5_station_winds.parquet'),('e','era5_station_extra.parquet')]:c.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('data/{file}')")
s=pd.read_csv(R/'data/openaq_in_pk_stations.csv');c.register('stations',s)
def q(sql):return c.execute(sql).df()
def table(name,sql):
 d=q(sql);d.to_csv(O/(name+'.csv'),index=False);print(name, d.head(12).to_string(index=False));return d
# %% [markdown]
# Does corruption affect conclusions?
#
# Count raw defects by instrument and provider before filtering. The upper guard quarantines obvious numerical failures; 1,000 and 2,000 µg/m³ are sensitivity cutoffs, not validated physical limits. Credible severe smog is retained by the broad working guard. Multiple readings in an hour may be legitimate: duplicates, conflicts and frequency are reported separately.
# %%
table('quality_by_station_sensor',"""SELECT p.location_id,p.sensors_id,p.country,s.provider,s.is_monitor,units,count(*) n,min(value) minimum,max(value) maximum,count(*) FILTER(WHERE value<0) negative,count(*) FILTER(WHERE value>10000 OR NOT isfinite(value)) corrupt,count(*) FILTER(WHERE value>1000 AND value<=10000) high_tail,count(*) FILTER(WHERE time IS NULL) invalid_time,count(DISTINCT (lat,lon)) coordinate_pairs,count(*) FILTER(WHERE lat IS NULL OR lon IS NULL OR lat NOT BETWEEN -90 AND 90 OR lon NOT BETWEEN -180 AND 180) invalid_coordinates FROM pm p LEFT JOIN stations s USING(location_id) GROUP BY ALL""")
table('raw_key_conflicts',"""SELECT country,count(*) duplicate_keys,sum(n-1) extra_rows,count(*) FILTER(WHERE vals>1) conflicting_keys FROM (SELECT country,location_id,sensors_id,time,count(*) n,count(DISTINCT value) vals FROM pm GROUP BY ALL HAVING count(*)>1) GROUP BY country""")
rows=[]
for cap in [1000,2000,10000]:
 for box,lat,lon in [('working',(27.5,34),(69,78)),('narrow',(28,33),(72,78)),('broad',(27,35),(68,79))]:
  d=q(f"SELECT country,count(*) n,count(DISTINCT location_id) stations,avg(value) reading_weighted_mean,median(value) median FROM pm WHERE units='µg/m³' AND value BETWEEN 0 AND {cap} AND lat BETWEEN {lat[0]} AND {lat[1]} AND lon BETWEEN {lon[0]} AND {lon[1]} GROUP BY country");d['cap']=cap;d['box']=box;rows.append(d)
pd.concat(rows).to_csv(O/'threshold_geography_sensitivity.csv',index=False)
table('observation_frequency',"""WITH x AS (SELECT country,location_id,sensors_id,time,lag(time) OVER(PARTITION BY location_id,sensors_id ORDER BY time) prev FROM pm WHERE time IS NOT NULL) SELECT country,date_diff('minute',prev,time) interval_minutes,count(*) n FROM x WHERE prev IS NOT NULL GROUP BY ALL""")
# %% [markdown]
# Which periods support simultaneous evaluation?
#
# Calendar completeness uses all expected UTC hours, including hours outside a station's observed lifespan. Qualifying station-day thresholds of 12, 18 and 24 hours test selection sensitivity. Candidate calendar-year panels use ≥70% hours; they are options, not evidence of an uninterrupted graph panel.
# %%
monthly=table('station_month_completeness',"""SELECT h.location_id,s.country,s.provider,s.is_monitor,date_trunc('month',time) AS month_label,count(*) observed_hours,max(day(last_day(time)))*24 expected_hours,count(*)/(max(day(last_day(time)))*24.0) completeness FROM h JOIN stations s USING(location_id) GROUP BY ALL""")
table('simultaneous_country_hours',"""WITH x AS (SELECT time,count(DISTINCT location_id) FILTER(WHERE country='IN') india,count(DISTINCT location_id) FILTER(WHERE country='PK') pakistan FROM h JOIN stations USING(location_id) GROUP BY time) SELECT year(time) AS year,count(*) observed_network_hours,count(*) FILTER(WHERE india>=5 AND pakistan>=5) simultaneous_5_each,count(*) FILTER(WHERE india>=20 AND pakistan>=20) simultaneous_20_each FROM x GROUP BY ALL""")
rows=[]
for need in [12,18,24]:
 d=q(f"WITH d AS (SELECT location_id,date_trunc('day',time) AS day,count(*) n FROM h GROUP BY ALL HAVING n>={need}) SELECT country,year(day) AS year,count(*) station_days,count(DISTINCT location_id) stations FROM d JOIN stations USING(location_id) GROUP BY ALL");d['minimum_hours']=need;rows.append(d)
pd.concat(rows).to_csv(O/'daily_completeness_sensitivity.csv',index=False)
pan=table('candidate_station_year_panels',"""SELECT h.location_id,s.country,s.provider,s.is_monitor,year(time) AS year,count(*) AS hours,count(*)/(CASE WHEN max(year(time))=2024 THEN 8784.0 ELSE 8760.0 END) annual_completeness,avg(pm25) mean_pm25 FROM h JOIN stations s USING(location_id) WHERE year(time) BETWEEN 2023 AND 2025 GROUP BY ALL""")
pan[pan.annual_completeness>=.7].to_csv(O/'recommended_station_year_options.csv',index=False)
table('provider_country_shift',"SELECT country,provider,is_monitor,count(*) AS hours,count(DISTINCT location_id) stations,median(pm25) median,quantile_cont(pm25,.95) p95 FROM h JOIN stations USING(location_id) GROUP BY ALL")
# %% [markdown]
# Do forecast endpoints exaggerate readiness?
#
# Compare 24-hour contiguous histories with endpoint targets and complete future trajectories. Counts are grouped by origin year and country for chronological design. Future target-side reanalysis in descriptive lag plots is an oracle diagnostic; it is not an operational feature.
# %%
c.execute("CREATE TABLE windows AS SELECT *,count(*) OVER(PARTITION BY location_id ORDER BY time RANGE BETWEEN INTERVAL '23 hours' PRECEDING AND CURRENT ROW) history FROM h")
rows=[]
for horizon in [24,48,72]:
 d=q(f"WITH x AS (SELECT *,count(*) OVER(PARTITION BY location_id ORDER BY time RANGE BETWEEN CURRENT ROW AND INTERVAL '{horizon} hours' FOLLOWING) future FROM windows) SELECT s.country,year(a.time) origin_year,count(*) origins,count(*) FILTER(WHERE history=24 AND b.pm25 IS NOT NULL) history_endpoint,count(*) FILTER(WHERE history=24 AND future={horizon+1}) history_full_future FROM x a LEFT JOIN h b ON a.location_id=b.location_id AND b.time=a.time+INTERVAL '{horizon} hours' JOIN stations s ON a.location_id=s.location_id GROUP BY ALL");d['horizon']=horizon;rows.append(d)
pd.concat(rows).to_csv(O/'forecast_trajectory_readiness.csv',index=False)
# Preserve left-join rows and masks; reanalysis is retrospective only.
c.execute("""COPY (SELECT h.*,s.country,s.provider,s.is_monitor,w.u10,w.v10,e.blh,e.t2m_c,e.rh,(w.u10 IS NOT NULL) wind_available,(e.blh IS NOT NULL) weather_available,'OpenAQ' pollution_source,'retrospective_reanalysis_not_forecast' weather_availability FROM h LEFT JOIN stations s USING(location_id) LEFT JOIN w ON h.location_id=w.location_id AND CAST(h.time AS TIMESTAMP)=w.time LEFT JOIN e ON h.location_id=e.location_id AND CAST(h.time AS TIMESTAMP)=e.time) TO 'data/integrated_retrospective.parquet' (FORMAT PARQUET,COMPRESSION ZSTD)""")
assert q("SELECT count(*) n FROM h").iloc[0,0]==q("SELECT count(*) n FROM read_parquet('data/integrated_retrospective.parquet')").iloc[0,0]
# %% [markdown]
# Are original and redistributed PAQI values consistent?
#
# Re-read the original ICARTT using its declared header length. Source missing and limit flags are counted rather than treated as PM2.5. The CSV is a transformation of these observations, not a second independent network. Match every derived CSV key against the original wide table.
# %%
f=next((R/'data/raw').glob('*.ict'))
with f.open() as fp:
 n=int(fp.readline().split(',')[0]);fp.seek(0);header=[next(fp).rstrip() for _ in range(n)]
(R/'outputs/manifests/paqi_header.txt').write_text('\n'.join(header))
wide=pd.read_csv(f,skiprows=n-1,skipinitialspace=True,on_bad_lines='warn');flags={str(flag):int(wide.iloc[:,1:].eq(flag).sum().sum()) for flag in [-9999,-7777,-8888]}
long=wide.melt(id_vars='datetime',var_name='site_id',value_name='original');long=long[~long.original.isin([-9999,-7777,-8888]) & long.original.notna()]
p=pd.read_csv(R/'data/paqi_all_data.csv',dtype={'site_id':str});m=p.merge(long,on=['datetime','site_id'],how='left',validate='one_to_one');print('Original rows',len(wide),'valid cells',len(long),'CSV rows',len(p),'unmatched',m.original.isna().sum(),'different',(m.pm25!=m.original).sum(),'flags',flags)
(R/'outputs/manifests/paqi_validation.json').write_text(json.dumps(dict(original_time_rows=len(wide),valid_cells=len(long),csv_rows=len(p),unmatched=int(m.original.isna().sum()),different=int((m.pm25!=m.original).sum()),flags=flags),indent=2))
del wide,long,m,p
# %% [markdown]
# Does common seasonality explain spatial correlation?
#
# Daily station anomalies remove each station's calendar-month mean. Comparing raw and anomaly correlations tests one confounder; it cannot establish transport. Pairs require at least 100 common qualifying days.
# %%
d=pd.read_parquet(R/'data/regional_station_daily.parquet');d['date']=pd.to_datetime(d.date);d['month']=d.date.dt.month;d['anomaly']=d.pm25-d.groupby(['location_id','month']).pm25.transform('mean')
wide=d.pivot(index='date',columns='location_id',values='anomaly');a=wide.corr(min_periods=100);pairs=pd.read_csv(O/'station_pair_correlations.csv');pairs['anomaly_correlation']=[a.loc[x,y] for x,y in zip(pairs.station_a,pairs.station_b)];pairs.to_csv(O/'spatial_anomaly_sensitivity.csv',index=False)
print(pairs.groupby('cross_border')[['correlation','anomaly_correlation']].median())
plt.figure(figsize=(10,5));plt.scatter(pairs.distance_km,pairs.anomaly_correlation,s=3,alpha=.15);plt.xlabel('Distance (km)');plt.ylabel('Monthly-anomaly correlation');plt.title('Daily station anomalies; ≥100 common days');plt.tight_layout();plt.savefig(R/'outputs/figures/spatial_anomalies.png',dpi=180);plt.close()
# %% [markdown]
# What is available at prediction time?
#
# Observed pollution history is usable only with an explicit reporting-latency assumption. ERA5 and EAC4 are retrospective reanalysis; future values are excluded from realistic forecasts. FIRMS features must use detections preceding the forecast origin and allow delivery latency. No acquisition-time latency metadata were supplied. An oracle-weather experiment must be reported separately. Cross-border evaluation should hold Pakistani stations out of training and use chronological splits within the selected later period; also stratify by provider and equipment.
# %% [markdown]
# Does local fire context change with radius and lag?
#
# For a labelled exploratory subset of ten stations per country with the most observed hours, count nominal/high-confidence vegetation detection pixels within 50, 100 and 200 km. Preceding-day windows exclude the current UTC day. A directional proxy uses source-to-station bearing within 45° of the daily ERA5 flow; it is not a dispersion calculation. All six annual country files are supplied, but satellite non-detection still does not establish absence of burning.
# %%
fire=[]
for path in sorted((R/'data').glob('viirs*.csv')):
 f=pd.read_csv(path,dtype={'acq_time':str});f=f[f.type.eq(0)&f.confidence.isin(['n','h'])];fire.append(f[['latitude','longitude','acq_date','frp']])
f=pd.concat(fire,ignore_index=True);f['date']=pd.to_datetime(f.acq_date);days=pd.date_range('2023-01-01','2025-12-31');dayidx=(f.date-days[0]).dt.days.to_numpy();la=np.radians(f.latitude.to_numpy());lo=np.radians(f.longitude.to_numpy())
coverage=pd.read_csv(O/'regional_openaq_station_coverage.csv');subset=coverage.sort_values('n_hours',ascending=False).groupby('country').head(10);exposures=[]
for site in subset.itertuples():
 lat=np.radians(site.latitude);lon=np.radians(site.longitude);dist=12742*np.arcsin(np.sqrt(np.clip(np.sin((la-lat)/2)**2+np.cos(la)*np.cos(lat)*np.sin((lo-lon)/2)**2,0,1)))
 # east/north source-to-receiver displacement in a local tangent approximation
 east=(lon-lo)*np.cos(lat);north=lat-la
 wind=q(f"SELECT date_trunc('day',time) date,avg(u10) u,avg(v10) v FROM w WHERE location_id={site.location_id} GROUP BY ALL").set_index('date').reindex(days)
 u=wind.u.to_numpy()[dayidx];v=wind.v.to_numpy()[dayidx];cos=(east*u+north*v)/(np.hypot(east,north)*np.hypot(u,v)+1e-12)
 for radius in [50,100,200]:
  mask=dist<=radius;counts=np.bincount(dayidx[mask],minlength=len(days));up=np.bincount(dayidx[mask&(cos>=np.cos(np.pi/4))],minlength=len(days))
  z=pd.DataFrame({'date':days,'location_id':site.location_id,'radius_km':radius,'detections':counts,'upwind_detections':up})
  for lag in [1,3,7]:z[f'preceding_{lag}d']=z.detections.shift(1).rolling(lag,min_periods=lag).sum()
  exposures.append(z)
exposure=pd.concat(exposures);exposure.to_parquet(R/'data/fire_exposure_subset.parquet',index=False)
x=exposure.merge(d[['location_id','date','pm25']],on=['location_id','date']);fireassoc=[]
for (station,radius),g in x.groupby(['location_id','radius_km']):
 for lag in [1,3,7]:
  a=g[['pm25',f'preceding_{lag}d']].dropna();fireassoc.append(dict(location_id=station,radius_km=radius,lag_days=lag,n=len(a),correlation=a.corr().iloc[0,1]))
pd.DataFrame(fireassoc).to_csv(O/'fire_radius_lag_associations_subset.csv',index=False);print('Fire exposure exploratory stations',subset.groupby('country').size().to_dict())
# %% [markdown]
# Additional supporting checks
#
# CAMS comparisons use native three-hour times, not interpolated pseudo-observations. Weather extremes and shared nearest grid cells need separate attention from pollution QA. City labels are retained only where supplied metadata explicitly identify locality; absent locality stays unresolved.
# %%
table('weather_quality',"SELECT count(*) n,min(t2m_c) min_temperature,max(t2m_c) max_temperature,min(rh) min_rh,max(rh) max_rh,min(blh) min_blh,max(blh) max_blh,min(tp_mm) min_precip,max(tp_mm) max_precip,count(*) FILTER(WHERE rh<0 OR rh>100 OR blh<0 OR tp_mm<0) suspicious FROM e")
table('cams_group_comparison',"""SELECT s.country,s.provider,s.is_monitor,month(h.time) calendar_month,count(*) matched,avg(b.pm2p5_ugm3-h.pm25) bias,avg(abs(b.pm2p5_ugm3-h.pm25)) mae,corr(b.pm2p5_ugm3,h.pm25) correlation FROM h JOIN read_parquet('data/cams_eac4_*_stations.parquet') b ON h.location_id=b.location_id AND CAST(h.time AS TIMESTAMP)=b.time JOIN stations s ON h.location_id=s.location_id GROUP BY ALL""")
# Use only explicit city locality values, excluding country names and missing strings.
s['city_metadata']=s.locality.where(s.locality.isin(['Lahore','Islamabad','Kolkata','Kanpur']))
s['city_label_source']=np.where(s.city_metadata.notna(),'supplied OpenAQ locality; not administrative boundary verified',None)
s.to_csv(O/'canonical_station_registry.csv',index=False)
c.unregister('stations');c.register('stations',s)
table('explicit_city_groups',"SELECT city_metadata,country,count(DISTINCT h.location_id) stations,count(*) AS hours,median(pm25) median FROM h JOIN stations USING(location_id) WHERE city_metadata IS NOT NULL GROUP BY ALL")
table('proposal_provider_presence',"SELECT s.country,s.provider,count(DISTINCT s.location_id) metadata_stations,count(DISTINCT p.location_id) measured_pm25_stations,count(p.value) pm25_rows FROM stations s LEFT JOIN pm p USING(location_id) GROUP BY ALL")
selected=s[s.location_id.isin(coverage.location_id)]
plt.figure(figsize=(10,7))
for (country,monitor),g in selected.groupby(['country','is_monitor']):plt.scatter(g.longitude,g.latitude,s=16,alpha=.6,label=f'{country}; monitor={monitor}',c={'IN':'#d97706','PK':'#0f766e'}[country],marker='s' if monitor else 'o')
plt.xlabel('Longitude');plt.ylabel('Latitude');plt.legend();plt.title('Observed regional PM2.5 stations by country and monitor flag');plt.tight_layout();plt.savefig(O/'selected_station_map.png',dpi=180);plt.close()
# Season by wind with counts; meteorological seasons are defined for grouping only.
table('season_wind_groups',"""SELECT country,is_monitor,CASE WHEN month(h.time) IN (12,1,2) THEN 'DJF' WHEN month(h.time) IN (3,4,5) THEN 'MAM' WHEN month(h.time) IN (6,7,8) THEN 'JJA' ELSE 'SON' END season,CASE WHEN sqrt(w.u10*w.u10+w.v10*w.v10)<1 THEN 'calm<1' WHEN sqrt(w.u10*w.u10+w.v10*w.v10)>=3 THEN 'windy>=3' ELSE '1to3' END wind_group,count(*) AS hours,count(DISTINCT h.location_id) stations,avg(pm25) mean_pm25,median(pm25) median_pm25 FROM h JOIN w ON h.location_id=w.location_id AND CAST(h.time AS TIMESTAMP)=w.time JOIN stations s ON h.location_id=s.location_id GROUP BY ALL""")
print('Explicit locality available',s.locality.notna().sum(),'of',len(s))
# Document actual schemas and source fields.
schemas={}
import pyarrow.parquet as pq
for p in (R/'data').glob('*.parquet'):
 schemas[p.name]=dict(schema=str(pq.read_schema(p)),rows=pq.ParquetFile(p).metadata.num_rows,provenance='Supplied station extraction' if p.name.startswith('era5_station') else 'Generated by src/aq_eda scripts; see notebook narrative')
(R/'outputs/manifests/processed_schemas.json').write_text(json.dumps(schemas,indent=2))

# %% [markdown]
# Severity, abrupt changes and directional wind groups
#
# Severity bands below are exploratory ranges of qualifying UTC daily means, not regulatory categories or hourly applications of a daily guideline. Abrupt jumps and flatlines are flags for review, not automatic exclusions. Direction bins describe flow toward a direction: u is eastward and v northward; meteorological wind-from direction differs by 180°.
# %%
table('daily_severity_groups',"SELECT country,year(date) AS year,CASE WHEN pm25<35 THEN 'below35' WHEN pm25<75 THEN '35to75' WHEN pm25<150 THEN '75to150' ELSE '150plus' END exploratory_daily_band,count(*) qualifying_station_days,count(DISTINCT location_id) stations FROM read_parquet('data/regional_station_daily.parquet') GROUP BY ALL")
table('abrupt_hourly_jumps',"WITH a AS (SELECT *,lag(pm25) OVER(PARTITION BY location_id ORDER BY time) prev,lag(time) OVER(PARTITION BY location_id ORDER BY time) prev_time FROM h) SELECT location_id,count(*) FILTER(WHERE date_diff('hour',prev_time,time)=1 AND abs(pm25-prev)>500) jumps_over500,max(abs(pm25-prev)) maximum_difference FROM a GROUP BY location_id")
windrows=[]
for calm in [1,2]:
 for windy in [3,5]:
  z=q(f"SELECT country,CASE WHEN sqrt(u10*u10+v10*v10)<{calm} THEN 'calm' WHEN sqrt(u10*u10+v10*v10)>={windy} THEN 'windy' ELSE 'middle' END wind_group,count(*) AS hours,count(DISTINCT h.location_id) stations,median(pm25) median FROM h JOIN w ON h.location_id=w.location_id AND CAST(h.time AS TIMESTAMP)=w.time JOIN stations s ON h.location_id=s.location_id GROUP BY ALL");z['calm_threshold']=calm;z['windy_threshold']=windy;windrows.append(z)
pd.concat(windrows).to_csv(O/'wind_threshold_sensitivity.csv',index=False)
table('wind_flow_direction_groups',"SELECT country,CAST(floor((degrees(atan2(w.u10,w.v10))+360+22.5)/45) AS INTEGER)%8 flow_toward_octant,count(*) AS hours,median(pm25) median FROM h JOIN w ON h.location_id=w.location_id AND CAST(h.time AS TIMESTAMP)=w.time JOIN stations s ON h.location_id=s.location_id WHERE sqrt(u10*u10+v10*v10)>=1 GROUP BY ALL")

# %% [markdown]
# Full regional pollution distributions
#
# These quantiles use all screened station-hours by country, provider and monitor flag. Hour weighting differs from the equal-station daily regional time series; compare both when interpreting source shifts. The histogram limits display to 2,000 µg/m³ and reports excluded display tails in the quantile table, rather than discarding them from the dataset.
# %%
table('pollution_distribution_groups',"SELECT country,provider,is_monitor,count(*) station_hours,min(pm25) minimum,quantile_cont(pm25,[0.01,0.25,0.5,0.75,0.95,0.99]) quantiles,max(pm25) maximum,count(*) FILTER(WHERE pm25>2000) over_display_limit FROM h JOIN stations USING(location_id) GROUP BY ALL")
bins=table('pollution_histogram_bins',"SELECT country,CAST(floor(pm25/20)*20 AS INTEGER) bin_lower,count(*) n FROM h JOIN stations USING(location_id) WHERE pm25<=2000 GROUP BY ALL")
for country,g in bins.groupby('country'):plt.step(g.sort_values('bin_lower').bin_lower,g.sort_values('bin_lower').n,where='post',label=country)
plt.yscale('log');plt.xlabel('Station-hour PM2.5 (µg/m³; display ≤2,000)');plt.ylabel('Observed station-hours');plt.legend();plt.title('Full regional screened hourly distribution');plt.tight_layout();plt.savefig(O/'pollution_distribution.png',dpi=180);plt.close()
# %% [markdown]
# Concrete chronological and cross-border evaluation option
#
# This is an EDA design option: train 2024–June 2025, validate July–August 2025, test September–December 2025. It exposes the test to smog season rather than randomly distributing hours. Pakistani rows are counted as held-out-country evaluation data in the India-only protocol, never training rows. The table counts 24-hour histories and endpoint availability with targets constrained inside each split. Annual ≥70% panels are selected descriptively using full coverage; a final benchmark should freeze that selection before examining model scores and also report broader missing-station sensitivity.
# %%
rows=[]
for name,start,end in [('train','2024-01-01','2025-07-01'),('validation','2025-07-01','2025-09-01'),('test','2025-09-01','2026-01-01')]:
 for horizon in [24,48,72]:
  z=q(f"SELECT s.country,s.provider,s.is_monitor,count(*) eligible_origins,count(DISTINCT a.location_id) stations,median(b.pm25) target_median,quantile_cont(b.pm25,.95) target_p95 FROM windows a JOIN h b ON a.location_id=b.location_id AND b.time=a.time+INTERVAL '{horizon} hours' JOIN stations s ON a.location_id=s.location_id WHERE a.history=24 AND a.time>=TIMESTAMPTZ '{start}' AND b.time<TIMESTAMPTZ '{end}' AND a.location_id IN (SELECT location_id FROM h WHERE year(time)=2025 GROUP BY location_id HAVING count(*)>=.7*8760) GROUP BY ALL");z['split']=name;z['horizon']=horizon;z['protocol_role']=np.where(z.country.eq('IN')&(name=='train'),'India training','evaluation / PK country holdout');rows.append(z)
pd.concat(rows).to_csv(O/'chronological_crossborder_option.csv',index=False)

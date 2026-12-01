# %% [markdown]
# Punjab–Delhi airshed: integrated exploratory analysis
#
# This analysis profiles the complete supplied OpenAQ archive, then focuses on PM2.5 stations within the explicitly provisional region 27.5–34°N, 69–78°E. It combines observed station pollution with nearest-cell ERA5 and CAMS and explores regional fire context. All input observations remain unchanged. Interpretation distinguishes data coverage, descriptive associations and forecasting availability.
# %%
from pathlib import Path
import pandas as pd,numpy as np,duckdb,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path.cwd(); R=R if (R/'data').exists() else R.parent
O=R/'results';O.mkdir(exist_ok=True)
c=duckdb.connect();c.execute("SET memory_limit='4GB'");c.execute('SET threads=3');c.execute("SET TimeZone='UTC'")
plt.rcParams.update({'figure.figsize':(11,5),'figure.dpi':130,'axes.spines.top':False,'axes.spines.right':False})
def fig(name):plt.tight_layout();plt.savefig(O/(name+'.png'));plt.close()
def query(sql):return c.execute(sql).df()
def view(name,path):c.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_parquet('{path}')")
s=pd.read_csv(R/'data/openaq_in_pk_stations.csv');c.register('stations',s)
view('pm',R/'data/openaq_pm25.parquet')
view('weather',R/'data/era5_station_extra.parquet');view('wind',R/'data/era5_station_winds.parquet')
print(pd.read_csv(O/'openaq_parameter_inventory.csv').to_string(index=False))
# %% [markdown]
# 1. Observation quality and regional coverage
#
# Pollutants and units are profiled separately. Regional PM2.5 is restricted to the observed µg/m³ unit. Negative readings and values above 10,000 µg/m³ are excluded from working descriptive means but counted. The very broad upper guard quarantines machine-scale corruption; it is an exploratory screening rule, not a validated sensor range. Source observations remain intact and sensitivity counts are reported. Identical sensor/time/value duplicates are collapsed; conflicting values for a sensor-hour are averaged and retained as an explicit limitation. Different sensors at the same location receive equal weight after hourly averaging. The UTC hour is the alignment key; local time is used only for daily-cycle interpretation.
# %%
quality=query('''SELECT country,units,count(*) observations,count(DISTINCT location_id) locations,count(DISTINCT sensors_id) sensors,min(time) first,max(time) last,count(*) FILTER(WHERE value<0) negative,count(*) FILTER(WHERE value=0) zeros,count(*) FILTER(WHERE value>1000) over_1000 FROM pm GROUP BY ALL''');quality.to_csv(O/'openaq_pm25_quality.csv',index=False);print(quality.to_string(index=False))
print('Upper-value sensitivity:',query('SELECT country,count(*) FILTER(WHERE value>1000) over_1000,count(*) FILTER(WHERE value>2000) over_2000,count(*) FILTER(WHERE value>10000) over_10000 FROM pm GROUP BY country').to_string(index=False))
print('Regional exact duplicate sensor/time/value rows:',query('''SELECT sum(n-1) duplicates FROM (SELECT count(*) n FROM pm WHERE lat BETWEEN 27.5 AND 34 AND lon BETWEEN 69 AND 78 GROUP BY location_id,sensors_id,time,value,units)''').to_string(index=False))
c.execute('''CREATE TABLE hourly AS WITH dedup AS (SELECT DISTINCT location_id,sensors_id,time,value FROM pm WHERE lat BETWEEN 27.5 AND 34 AND lon BETWEEN 69 AND 78 AND parameter='pm25' AND units='µg/m³' AND value BETWEEN 0 AND 10000 AND time IS NOT NULL), sensor_hour AS (SELECT location_id,sensors_id,date_trunc('hour',time) time,avg(value) pm25,count(*) readings FROM dedup GROUP BY ALL) SELECT location_id,time,avg(pm25) pm25,count(*) sensors,sum(readings) readings FROM sensor_hour GROUP BY ALL''')
c.execute(f"COPY hourly TO '{R/'data/regional_hourly_pm25.parquet'}' (FORMAT PARQUET,COMPRESSION ZSTD)")
coverage=query('''SELECT h.location_id,s.country,s.provider,s.is_monitor,s.latitude,s.longitude,count(*) AS n_hours,min(time) first,max(time) last,avg(pm25) mean_pm25,median(pm25) median_pm25,count(*)/(date_diff('hour',min(time),max(time))+1.0) lifespan_completeness FROM hourly h LEFT JOIN stations s USING(location_id) GROUP BY ALL''');coverage.to_csv(O/'regional_openaq_station_coverage.csv',index=False);print('Regional observed station counts:',coverage.groupby('country').size().to_string())
monthly=query('''SELECT location_id,strftime(time,'%Y-%m') AS month_label,count(*) AS n_hours FROM hourly GROUP BY ALL''')
heat=monthly.pivot(index='location_id',columns='month_label',values='n_hours').fillna(0);den=pd.Series(pd.to_datetime(heat.columns).days_in_month*24,index=heat.columns);heat=heat.div(den,axis=1)
plt.figure(figsize=(13,9));plt.imshow(heat,aspect='auto',vmin=0,vmax=1,cmap='YlGnBu');plt.colorbar(label='Fraction of UTC month observed');plt.xticks(range(0,len(heat.columns),3),heat.columns[::3],rotation=60);plt.ylabel('Observed regional station');plt.title('OpenAQ regional PM2.5 completeness');fig('09_openaq_coverage')
# %% [markdown]
# 2. Country comparisons and changing networks
#
# Comparisons use station-day averages with at least 18 observed hours. Country means give equal weight to contributing stations. Country and monitor type remain separate because provider and equipment differences can confound cross-border comparisons. This regional box is exploratory; the final geographic boundary and station inclusion thresholds require project decisions informed by these results.
# %%
c.execute('''CREATE TABLE daily AS SELECT location_id,date_trunc('day',time)::DATE date,avg(pm25) pm25,count(*) AS n_hours FROM hourly GROUP BY ALL HAVING count(*)>=18''')
daily=query('''SELECT d.*,s.country,s.provider,s.is_monitor FROM daily d LEFT JOIN stations s USING(location_id)''');daily.to_parquet(R/'data/regional_station_daily.parquet',index=False)
network=daily.groupby(['date','country']).agg(pm25=('pm25','mean'),stations=('location_id','nunique')).reset_index();network.to_csv(O/'regional_country_daily.csv',index=False)
fig_,ax=plt.subplots(2,1,figsize=(12,7),sharex=True)
for country,color in [('IN','#d97706'),('PK','#0f766e')]:
 x=network[network.country.eq(country)];ax[0].plot(x.date,x.pm25,label=country,c=color,lw=.7);ax[1].plot(x.date,x.stations,label=country,c=color)
ax[0].set_ylabel('PM2.5 (µg/m³)');ax[0].legend();ax[0].set_title('Available-network country means within the study box');ax[1].set_ylabel('Contributing stations');fig('10_country_daily')
print(daily.groupby(['country','is_monitor']).pm25.agg(['count','median','mean']).to_string())
# Fixed-panel sensitivity for 2023–2025: deliberately explicit threshold.
daily['year']=pd.to_datetime(daily.date).dt.year
annual=daily[daily.year.between(2023,2025)].groupby(['location_id','year']).size().unstack(fill_value=0)
fixed=annual.index[(annual.reindex(columns=[2023,2024,2025],fill_value=0)>=240).all(axis=1)]
print('Stations with ≥240 qualifying days in each of 2023–2025:',len(fixed))
fixedsum=daily[daily.location_id.isin(fixed)&daily.year.between(2023,2025)].groupby(['country','year']).pm25.agg(['count','mean','median']);fixedsum.to_csv(O/'fixed_panel_year_comparison.csv');print(fixedsum.to_string())
# %% [markdown]
# 3. ERA5 coverage, join integrity and weather associations
#
# The supplied station tables represent nearest-grid-cell reanalysis values, not weather instruments at individual sites. They are interpreted as UTC. We check unique station/time keys before joining. Humidity associations are descriptive and do not define a PM2.5 calibration. Precipitation conversion exists in the source preparation script, but its accumulation semantics need source-GRIB validation before rainfall totals are interpreted.
# %%
for name in ['weather','wind']:
 print(name,query(f'''SELECT count(*) AS row_count,count(DISTINCT location_id) stations,min(time) first,max(time) last FROM {name}''').to_string(index=False))
 duplicate=query(f'''SELECT count(*) duplicates FROM (SELECT location_id,time,count(*) n FROM {name} GROUP BY ALL HAVING count(*)>1)''').iloc[0,0]
 print(name,'duplicate station-time groups:',duplicate)
 if duplicate:raise ValueError('Resolve weather duplicate keys before joining')
c.execute('''CREATE TABLE joined AS SELECT h.*,s.country,s.is_monitor,w.blh,w.t2m_c,w.rh,w.tp_mm,v.u10,v.v10,sqrt(v.u10*v.u10+v.v10*v.v10) wind_speed FROM hourly h LEFT JOIN stations s USING(location_id) LEFT JOIN weather w ON h.location_id=w.location_id AND CAST(h.time AS TIMESTAMP)=w.time LEFT JOIN wind v ON h.location_id=v.location_id AND CAST(h.time AS TIMESTAMP)=v.time''')
assert query('SELECT count(*) n FROM joined').iloc[0,0] == query('SELECT count(*) n FROM hourly').iloc[0,0]
match=query('''SELECT country,count(*) pollution_hours,count(blh)*1.0/count(*) extra_match,count(u10)*1.0/count(*) wind_match FROM joined GROUP BY country''');match.to_csv(O/'weather_join_rates.csv',index=False);print(match.to_string(index=False))
assoc=query('''SELECT country,is_monitor,month(time) AS calendar_month,CASE WHEN wind_speed<1 THEN '0–1' WHEN wind_speed<3 THEN '1–3' WHEN wind_speed<5 THEN '3–5' ELSE '5+' END wind_bin,count(*) n,avg(pm25) mean_pm25,median(pm25) median_pm25 FROM joined WHERE wind_speed IS NOT NULL GROUP BY ALL''');assoc.to_csv(O/'wind_grouped_pm25.csv',index=False)
# Station-hour sample is only for scatter visualizations, not coverage or tables.
sample=query('''SELECT pm25,wind_speed,rh,blh,t2m_c,country FROM joined USING SAMPLE 150000 ROWS (reservoir,42)''')
fig_,ax=plt.subplots(1,3,figsize=(14,4))
for a,v,label in zip(ax,['wind_speed','rh','blh'],['Wind speed (m/s)','Relative humidity (%)','Boundary-layer height (m)']):
 z=sample.dropna(subset=[v,'pm25']);a.hexbin(z[v],z.pm25,gridsize=45,bins='log',mincnt=1,cmap='viridis');a.set_xlabel(label);a.set_ylabel('PM2.5 (µg/m³)')
fig('11_weather_associations')
# %% [markdown]
# 4. Station relationships and temporal persistence
#
# Pairwise associations use qualifying station-days with at least 100 common days. Shared seasonality and provider effects can produce correlation without physical transport. We report overlap alongside correlations. Persistence summaries and exact future-target matches help evaluate the proposed forecast horizons; they are not model scores.
# %%
wide=daily.pivot(index='date',columns='location_id',values='pm25');corr=wide.corr(min_periods=100)
cs=coverage.set_index('location_id');pairs=[]
ids=list(corr.columns)
for i,a in enumerate(ids):
 for b in ids[i+1:]:
  rho=corr.loc[a,b]
  if pd.isna(rho):continue
  la,lo=cs.loc[a,['latitude','longitude']];lb,lob=cs.loc[b,['latitude','longitude']]
  hav=np.sin(np.radians(lb-la)/2)**2+np.cos(np.radians(la))*np.cos(np.radians(lb))*np.sin(np.radians(lob-lo)/2)**2
  pairs.append((a,b,float(6371*2*np.arcsin(np.sqrt(np.clip(hav,0,1)))),rho,int((wide[a].notna()&wide[b].notna()).sum()),cs.loc[a,'country']!=cs.loc[b,'country']))
pairs=pd.DataFrame(pairs,columns=['station_a','station_b','distance_km','correlation','overlap_days','cross_border']);pairs.to_csv(O/'station_pair_correlations.csv',index=False)
for cross,color in [(False,'#64748b'),(True,'#0f766e')]:
 z=pairs[pairs.cross_border.eq(cross)];plt.scatter(z.distance_km,z.correlation,s=3,alpha=.15,label='Cross-border' if cross else 'Same-country',c=color)
plt.xlabel('Station distance (km)');plt.ylabel('Daily PM2.5 Pearson correlation');plt.legend();plt.title('Spatial association with ≥100 overlapping qualifying days');fig('12_distance_correlation')
forecast=[]
for horizon in [24,48,72]:
 z=query(f'''SELECT s.country,count(*) origin_hours,count(t.pm25) available_targets FROM hourly a LEFT JOIN hourly t ON a.location_id=t.location_id AND t.time=a.time+INTERVAL '{horizon} hours' LEFT JOIN stations s ON a.location_id=s.location_id GROUP BY s.country''');z['horizon_hours']=horizon;forecast.append(z)
forecast=pd.concat(forecast);forecast.to_csv(O/'forecast_target_availability.csv',index=False);print(forecast.to_string(index=False))
# %% [markdown]
# 5. PAQI/OpenAQ overlap
#
# Coordinates define candidate site matches, not independent proof of duplicate instruments. We retain all candidates within 50 metres and compare hourly observations before choosing any source preference. Agreement is evidence about duplicated data; discrepancy may reflect processing, timing or different colocated sensors. PAQI is not appended to OpenAQ in this checkpoint.
# %%
p=pd.read_csv(R/'data/paqi_2023_2026.csv',dtype={'site_id':str});p['time']=pd.to_datetime(p.datetime,utc=True)
loc=p.groupby('site_id')[['lat','lon']].first();pk=s[s.country.eq('PK')];matches=[]
for site,row in loc.iterrows():
 la=np.radians(pk.latitude.values-row.lat);lo=np.radians(pk.longitude.values-row.lon)
 dist=6371000*2*np.arcsin(np.sqrt(np.clip(np.sin(la/2)**2+np.cos(np.radians(row.lat))*np.cos(np.radians(pk.latitude.values))*np.sin(lo/2)**2,0,1)))
 for pos in np.where(dist<=50)[0]:matches.append((site,int(pk.iloc[pos].location_id),float(dist[pos])))
matches=pd.DataFrame(matches,columns=['site_id','location_id','distance_m']);matches.to_csv(O/'paqi_openaq_candidate_sites.csv',index=False)
c.register('paqi',p[['site_id','time','pm25']]);c.register('matches',matches)
agreement=query('''SELECT m.site_id,m.location_id,count(*) matched_hours,avg(abs(p.pm25-a.pm25)) mae,median(abs(p.pm25-a.pm25)) median_absolute_difference,corr(p.pm25,a.pm25) correlation,avg(CASE WHEN abs(p.pm25-a.pm25)<0.0001 THEN 1.0 ELSE 0 END) exact_fraction FROM paqi p JOIN matches m USING(site_id) JOIN hourly a ON a.location_id=m.location_id AND a.time=p.time GROUP BY ALL''');agreement.to_csv(O/'paqi_openaq_agreement.csv',index=False);print('PAQI sites with candidate matches:',matches.site_id.nunique());print(agreement[['matched_hours','mae','correlation','exact_fraction']].describe().to_string())
# %% [markdown]
# 6. Fire context and CAMS comparison
#
# Regional fire counts describe activity in the selected box and do not represent station-specific exposure. Missing years are not converted into zero detections. Fire count correlations are exploratory associations subject to shared seasonality. CAMS is compared at its native three-hour timestamps using the same UTC station/hour keys; concentrations are converted from kg/m³ to µg/m³. Nearest grid cells are regional estimates and may be shared by several stations.
# %%
f=[]
for path in sorted((R/'data').glob('viirs*.csv')):
 d=pd.read_csv(path,usecols=['latitude','longitude','acq_date','type','confidence','frp']);d=d[d.latitude.between(27.5,34)&d.longitude.between(69,78)&d.type.eq(0)];f.append(d)
f=pd.concat(f);fire=f.groupby('acq_date').agg(detections=('type','size'),frp_sum=('frp','sum'));fire.index=pd.to_datetime(fire.index)
fire=fire.reindex(pd.date_range('2023-01-01','2025-12-31'),fill_value=0)
regional=daily.groupby('date').pm25.mean();regional.index=pd.to_datetime(regional.index)
fire['pm25']=regional;fire['detections_lag1']=fire.detections.shift(1);fire['detections_lag2']=fire.detections.shift(2);fire.to_csv(O/'regional_fire_pollution_daily.csv')
print('Regional descriptive correlations:',fire[['pm25','detections','detections_lag1','detections_lag2']].corr().round(3).to_string())
fig_,ax=plt.subplots(2,1,figsize=(12,7),sharex=True);ax[0].plot(fire.index,fire.pm25,c='#0f766e');ax[0].set_ylabel('Regional PM2.5');ax[1].plot(fire.index,fire.detections,c='#d97706');ax[1].set_ylabel('Fire detection pixels');ax[0].set_title('Regional PM2.5 and presumed vegetation-fire detections');fig('13_fire_context')
view('cams',str(R/'data/cams_eac4_*_stations.parquet'))
comparison=query('''SELECT a.location_id,s.country,count(*) matched_times,avg(a.pm25) observed_mean,avg(b.pm2p5_ugm3) cams_mean,avg(b.pm2p5_ugm3-a.pm25) cams_bias,avg(abs(b.pm2p5_ugm3-a.pm25)) mae,corr(a.pm25,b.pm2p5_ugm3) correlation FROM hourly a JOIN cams b ON a.location_id=b.location_id AND CAST(a.time AS TIMESTAMP)=b.time LEFT JOIN stations s ON a.location_id=s.location_id GROUP BY ALL''');comparison.to_csv(O/'cams_station_comparison.csv',index=False);print(comparison.groupby('country')[['matched_times','cams_bias','mae','correlation']].median().to_string())
plt.scatter(comparison.observed_mean,comparison.cams_mean,c=comparison.correlation,cmap='viridis',s=20);plt.colorbar(label='Temporal correlation');plt.xlabel('Station observed mean (µg/m³)');plt.ylabel('CAMS matched-time mean (µg/m³)');plt.title('CAMS versus observations at matched three-hour timestamps');fig('14_cams_comparison')
# %% [markdown]
# 7. What these results support—and what remains a modelling decision
#
# Use the computed coverage and provider composition to select stations and periods. Do not interpret the Indian/Pakistani contrast as a pure geographic effect: monitoring systems differ. Preserve a source overlap policy rather than concatenating networks. Weather and fire associations motivate features but do not establish causation or validate a switching graph.
#
# Forecast target availability here checks the endpoint only; it is an upper bound on usable training windows because input-history continuity and quality constraints also matter. Future reanalysis must not enter a real-time forecast as though available at the prediction origin. Cross-border evaluation needs both temporal separation and an explicit policy for held-out Pakistani measurements.
#
# The supplemental notebooks verify original PAQI transformations, spot-check native ERA5 wind values, explore station-specific fire radii/lags and deseasonalized spatial relationships, retain explicit locality labels, and quantify period/panel options. Precipitation accumulation semantics, instrument calibration, a physical airshed boundary and operational reporting latencies remain unresolved. Spike/calm definitions are exploratory and must be frozen independently of evaluation outcomes. No forecasting models were trained by this EDA.

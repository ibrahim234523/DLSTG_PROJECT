# %% [markdown]
# Residual high-tail review
#
# The broad numerical guard is not proof of sensor validity. In particular, retained values such as 9,999.9 µg/m³ warrant sentinel/saturation investigation. Without upstream instrument flags we cannot classify every such observation. Count repeated tail values, their providers and affected sensors rather than silently treating every retained extreme as genuine smog or deleting all extremes. The stricter-threshold sensitivity quantifies the impact on descriptive summaries.
# %%
from pathlib import Path
import duckdb,pandas as pd
R=Path.cwd();O=R/'outputs/tables';c=duckdb.connect();c.execute("SET memory_limit='1GB'");s=pd.read_csv('data/openaq_in_pk_stations.csv');c.register('stations',s)
for name,sql in [('retained_tail_repeated_values',"SELECT value,count(*) readings,count(DISTINCT p.location_id) stations,count(DISTINCT sensors_id) sensors,string_agg(DISTINCT provider,', ') providers FROM read_parquet('data/openaq_pm25.parquet') p LEFT JOIN stations s USING(location_id) WHERE units='µg/m³' AND value>1000 AND value<=10000 GROUP BY value ORDER BY readings DESC LIMIT 100"),('retained_tail_station_context',"SELECT p.location_id,s.name,s.provider,s.is_monitor,count(*) total_rows,count(*) FILTER(WHERE value>1000 AND value<=10000) retained_high_rows,min(time) first_utc,max(time) last_utc,max(value) raw_maximum FROM read_parquet('data/openaq_pm25.parquet') p LEFT JOIN stations s USING(location_id) WHERE lat BETWEEN 27.5 AND 34 AND lon BETWEEN 69 AND 78 GROUP BY ALL HAVING retained_high_rows>0 ORDER BY retained_high_rows DESC")]:
 d=c.execute(sql).df();d.to_csv(O/(name+'.csv'),index=False);print(name);print(d.head(12).to_string(index=False))
print(pd.read_csv(O/'threshold_geography_sensitivity.csv').query("box=='working'").to_string(index=False))

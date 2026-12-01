from pathlib import Path
import duckdb,time
R=Path(__file__).resolve().parents[2]
c=duckdb.connect(str(R/'analysis.duckdb'));c.execute("SET memory_limit='5GB'");c.execute('SET threads=4');c.execute("SET TimeZone='UTC'")
c.execute("CREATE OR REPLACE TABLE stations AS SELECT * FROM read_csv_auto(?)",[str(R/'data/openaq_in_pk_stations.csv')])
start=time.time()
# One full pass: retain PM2.5 at all locations, while profiling all parameters.
c.execute('''CREATE OR REPLACE VIEW aq_stage AS SELECT location_id::BIGINT location_id,sensors_id::BIGINT sensors_id,try_cast(datetime AS TIMESTAMPTZ) time,try_cast(lat AS DOUBLE) lat,try_cast(lon AS DOUBLE) lon,parameter,units,try_cast(value AS DOUBLE) value,country FROM read_csv(''' + "'" + str(R/'data/openaq_in_pk_2023_2026.csv.gz').replace("'","''") + "'" + ''',header=true,all_varchar=true)''')
print('Archive scan configured',round(time.time()-start),flush=True)
c.execute('''COPY (SELECT country,parameter,units,count(*) rows,count(DISTINCT location_id) stations,min(time) first,max(time) last,count(*) FILTER(WHERE time IS NULL) invalid_time,count(*) FILTER(WHERE value IS NULL) null_value,count(*) FILTER(WHERE value<0) negative,min(value) minimum,max(value) maximum FROM aq_stage GROUP BY ALL) TO ? (HEADER,DELIMITER ',')''',[str(R/'results/openaq_parameter_inventory.csv')])
c.execute("COPY (SELECT * FROM aq_stage WHERE parameter='pm25') TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[str(R/'data/openaq_pm25.parquet')])
print('PM2.5 extracted',flush=True)
c.execute('DROP VIEW aq_stage');c.execute('CHECKPOINT');c.close()

"""Download original project inputs from the user-supplied public Drive collection.
No credentials or expiring signed URLs are stored. Existing complete files are reused.
"""
from pathlib import Path
from html.parser import HTMLParser
import urllib.request,urllib.parse,shutil,concurrent.futures
ROOT=Path(__file__).resolve().parent
FILES=[
('1H2oM0GrM1xAacAimLAMaGisiywXilhuy','openaq_in_pk_stations.csv',165445),
('1Qy2Jbkx2n4ZdM_ammB2Kq06Zw78-ADu9','paqi_2023_2026.csv',77769867),
('1o0PoJor0WtXqHPZs6aHSVUa7A6vkTkPY','openaq_in_pk_2023_2026.csv.gz',1669698839),
('1VjIEErOmls7aj6fqgc0xHngZM-ULsc4T','era5_station_extra.parquet',616717276),
('16Ba6JZzXy3Stx70C_UtRrLxJ16BuMn64','era5_station_winds.parquet',592301999),
('1IXElzNQ-0WBriq3Lnla08_Mu9A5gwDGW','cams_eac4_2025.grib',56134080),
('1KqBCHA2cykEmOQHVZu2K2J7ofAt6SoHQ','cams_eac4_2024.grib',56287872),
('1F9hBgI-3v2pOXnJn-5Ui_o5HF8d5w8nD','cams_eac4_2023.grib',56134080),
('10O_lBg6de0Tn64eOCfAcaJ4psHs_Z02L','viirs-snpp_2025_Pakistan.csv',5448650),
('1ZX1ey-eUlntq-fUlWsYXGKe3skCA0P5j','viirs-snpp_2025_India.csv',50570367),
('1gMJp-Ut_bk8dPDGrhhI90z_ionK4Nu3R','viirs-snpp_2024_Pakistan.csv',5205198),
('19bFmjGvtxv5TAfHqj22LAnStVqyXOu-q','viirs-snpp_2024_India.csv',43219694),
('1gYnpkHmE9VPnLPl3h6y0a5IRrRRab48N','viirs-snpp_2023_Pakistan.csv',4104596),
('1nkqVmyprlT8_YSW_YlZ43DpRYluR58cz','viirs-snpp_2023_India.csv',45363702)]
class Form(HTMLParser):
 def __init__(self):super().__init__();self.action=None;self.params={}
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='form' and a.get('id')=='download-form':self.action=a.get('action')
  if tag=='input' and a.get('type')=='hidden' and 'name' in a:self.params[a['name']]=a.get('value','')
def download(item):
 id,name,size=item;p=ROOT/'data'/name;p.parent.mkdir(exist_ok=True)
 if p.exists() and p.stat().st_size==size:return name,'existing'
 response=urllib.request.urlopen('https://drive.google.com/uc?'+urllib.parse.urlencode({'export':'download','id':id}),timeout=90)
 if 'text/html' in response.headers.get('Content-Type',''):
  form=Form();form.feed(response.read().decode());response.close()
  if not form.action:raise RuntimeError(name+': Drive did not return a download form')
  response=urllib.request.urlopen(form.action+'?'+urllib.parse.urlencode(form.params),timeout=90)
 with response,p.with_suffix(p.suffix+'.partial').open('wb') as f:shutil.copyfileobj(response,f,1024*1024)
 temp=p.with_suffix(p.suffix+'.partial')
 if temp.stat().st_size!=size:raise RuntimeError(name+': size mismatch; source may have changed')
 temp.replace(p);return name,'downloaded'
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  for result in pool.map(download,FILES):print(result,flush=True)

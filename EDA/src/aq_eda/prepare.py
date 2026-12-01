from pathlib import Path
import zipfile,json,shutil,hashlib
from inputs import input_archives
R=Path(__file__).resolve().parents[2];cfg=json.loads((R/'config/analysis.json').read_text());out=R/cfg['raw_dir'];out.mkdir(exist_ok=True,parents=True);manifest=[]
(R/'outputs/manifests').mkdir(exist_ok=True,parents=True)
for p in input_archives():
 with zipfile.ZipFile(p) as z:
  for i in z.infolist():
   manifest.append(dict(archive=str(p),member=i.filename,bytes=i.file_size,crc32=f'{i.CRC:08x}'))
   if i.is_dir() or 'era5_wind_data' in i.filename:continue
   target=out/Path(i.filename).name
   if not target.exists():
    with z.open(i) as source,target.open('wb') as dest:shutil.copyfileobj(source,dest,8*1024*1024)
   link=R/'data'/target.name
   if not link.exists():link.symlink_to(Path('raw')/target.name)
(R/'outputs/manifests/archive_inventory.json').write_text(json.dumps(manifest,indent=2))

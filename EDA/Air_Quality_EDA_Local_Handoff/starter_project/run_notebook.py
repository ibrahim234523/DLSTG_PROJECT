from pathlib import Path
import nbformat,base64,os,time
from nbclient import NotebookClient
from nbconvert import HTMLExporter
R=Path(__file__).resolve().parent
import sys
source_name=sys.argv[1] if len(sys.argv)>1 else 'integrated_analysis.py'
advanced=source_name=='forecast_groups.py'
text=(R/source_name).read_text();cells=[]
for part in text.split('# %%'):
 if not part.strip():continue
 lines=part.splitlines()
 if lines[0].strip()=='[markdown]':
  cells.append(nbformat.v4.new_markdown_cell('\n'.join(l[2:] if l.startswith('# ') else '' if l=='#' else l for l in lines[1:])))
 else:
  source='\n'.join(lines).strip()
  # Embed saved figures into the executed notebook as well as separate files.
  if 'def fig(name):' in source:
   source=source.replace("def fig(name):plt.tight_layout();plt.savefig(O/(name+'.png'));plt.close()", "def fig(name):\n    from IPython.display import display,Image\n    plt.tight_layout();plt.savefig(O/(name+'.png'));plt.close();display(Image(filename=str(O/(name+'.png'))))")
  cells.append(nbformat.v4.new_code_cell(source))
n=nbformat.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}})
p=R/'notebooks'/('03_forecast_groups_executed.ipynb' if advanced else '02_integrated_eda_executed.ipynb');nbformat.write(n,p)
try:
 import io,contextlib,IPython.display
 os.chdir(R)
 namespace={}
 for idx,cell in enumerate(n.cells):
  if cell.cell_type!='code':continue
  print('Executing cell',idx,flush=True)
  cell.execution_count=idx;cell.outputs=[]
  def capture(obj):
   if hasattr(obj,'data'):
    data=obj.data
    if isinstance(data,bytes):data=base64.b64encode(data).decode()
    cell.outputs.append(nbformat.v4.new_output('display_data',data={'image/png':data},metadata={}))
  IPython.display.display=capture
  stream=io.StringIO()
  with contextlib.redirect_stdout(stream):exec(cell.source,namespace)
  cell.outputs.insert(0,nbformat.v4.new_output('stream',name='stdout',text=stream.getvalue()))
  nbformat.write(n,p)
finally:nbformat.write(n,p)
exporter=HTMLExporter();exporter.exclude_input=True
body,_=exporter.from_notebook_node(n)
(R/('Forecast_Groups_EDA.html' if advanced else 'Integrated_Air_Quality_EDA.html')).write_text(body)
print('Integrated notebook executed and HTML report exported',flush=True)

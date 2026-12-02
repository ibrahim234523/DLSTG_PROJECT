from pathlib import Path
import sys,subprocess,nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter
R=Path(__file__).resolve().parents[2]
for name in sys.argv[1:] or ['integrated_analysis','forecast_groups','extended']:
 text=(R/'src/aq_eda'/f'{name}.py').read_text();cells=[]
 for part in text.split('# %%'):
  if not part.strip():continue
  lines=part.splitlines()
  if lines[0].strip()=='[markdown]':cells.append(nbformat.v4.new_markdown_cell('\n'.join(l[2:] if l.startswith('# ') else '' for l in lines[1:])))
  else:
   source='\n'.join(lines).strip().replace("def fig(name):plt.tight_layout();plt.savefig(O/(name+'.png'));plt.close()", "def fig(name):\n from IPython.display import display,Image\n plt.tight_layout();plt.savefig(O/(name+'.png'));plt.close();display(Image(filename=str(O/(name+'.png'))))")
   cells.append(nbformat.v4.new_code_cell(source))
 n=nbformat.v4.new_notebook(cells=cells,metadata={'kernelspec':{'name':'python3','display_name':'Python 3','language':'python'}})
 print('Executing',name,flush=True)
 try:NotebookClient(n,timeout=7200,resources={'metadata':{'path':str(R)}}).execute()
 finally:nbformat.write(n,R/'notebooks'/f'{name}.ipynb')
 e=HTMLExporter();e.exclude_input=True;body,_=e.from_notebook_node(n);(R/'reports'/f'{name}.html').write_text(body)
 print('Finished',name,flush=True)

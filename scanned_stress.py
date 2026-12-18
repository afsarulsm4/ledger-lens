"""1,000 raster pages with distinct IDs, uploaded as one PDF."""
import time
import pymupdf
from test_system import api,base,image,sample

with pymupdf.open() as pdf:
    for n in range(1000):
        page=pdf.new_page(width=450,height=252)
        page.insert_image(page.rect,stream=image(sample.replace('INV123',f'INV{n:05d}'),'JPEG'))
    raw=pdf.tobytes(deflate=True)
    print('PDF bytes',len(raw),flush=True)
start=time.perf_counter()
doc=api.post(base+'/batches',files={'files':('scans.pdf',raw)}).json()['documents'][0]
prefix=base+'/documents/'+doc
last=-1
while time.perf_counter()-start<1800:
    status=api.get(prefix+'/status').json()
    if status['done']//100!=last:
        last=status['done']//100
        print(status['done'],'pages processed',flush=True)
    if status['status'] in ('failed','completed'): break
    time.sleep(.5)
elapsed=time.perf_counter()-start
assert status['status']=='completed' and status['done']==1000,status
rows=[]
for offset in range(0,1000,500):
    rows+=api.get(prefix+f'/results?offset={offset}&limit=500').json()
hits=sum(r['payload']['invoice_number']==f"INV{r['refs'][0]-1:05d}" for r in rows if len(r['refs'])==1)
print(f'Processed 1,000 image-only pages in {elapsed:.3f} seconds. Extracted {len(rows)} records. Exact ID and page matches {hits}/1000.',flush=True)
